import datetime
import mimetypes
import os
import uuid

from bson import ObjectId
from flask import (
    Blueprint,
    Response,
    request,
    redirect,
    url_for,
    abort,
    current_app,
    jsonify,
    send_from_directory,
)
from werkzeug.utils import secure_filename
from werkzeug.security import safe_join
from pbshm.authentication import authenticate_request
from pbshm.timekeeper import datetime_to_nanoseconds_since_epoch

from pbshm.ims.db import structure_collection

# Create the Files Blueprint
file_bp = Blueprint("files", __name__, url_prefix="/files", template_folder="templates")


# document helper functions
def _load_structure_or_404(id):
    """Loads a structure document by id, aborting with 404 if it doesn't exist."""
    structure = next(
        structure_collection().aggregate(
            [{"$match": {"_id": ObjectId(id)}}, {"$limit": 1}]
        ),
        None,
    )
    if structure is None:
        abort(404)
    structure["id"] = structure["_id"]
    return structure


def _resource_at(doc, resource, index):
    """Bounds-checked doc[resource][index]; aborts 404 if index is out of range."""
    if not (0 <= index < len(doc[resource])):
        abort(404)
    return doc[resource][index]


def _remove_at(items, index):
    """Bounds-checked removal of items[index]; aborts 404 if index is out of range."""
    if not (0 <= index < len(items)):
        abort(404)
    items.pop(index)


def _mutate_and_redirect(id, field_name, mutate, anchor=None):
    """Load the underlying document, applies the mutate function and then updates the document"""
    # load document
    document = _load_structure_or_404(id)
    # find target by dotted path in field name
    path = field_name.split(".")
    target = document
    for part in path[:-1]:
        target = target[part]
    # mutate the target and update db
    mutate(target)
    structure_collection().update_one(
        {"_id": ObjectId(id)}, {"$set": {field_name: target[path[-1]]}}
    )
    # redirect
    return redirect(
        url_for(
            f"{request.blueprints[1 if len(request.blueprints) > 1 else 0]}.view",
            id=id,
            _anchor=anchor or f"{field_name.replace('.', '_')}_section",
        )
    )


# custom flask global jinja functions
def _catalogue_data(id: str = None) -> list[dict]:
    if id:
        files = _load_structure_or_404(id=id).get("files", {})
        return files["uploads"] if "uploads" in files else []

    files = []
    for file in structure_collection().aggregate(
        {"$project": {"_id": 0, "files.uploads": 1}},
        {"$unwind": {"path": "$files.uploads"}},
    ):
        files.append(file["files"]["uploads"])
    return files


def _supported_file_types() -> list[dict]:
    file_types = {
        "image": ["jpg", "jpeg", "png", "gif", "bmp", "tiff"],
        "document": ["pdf", "doc", "docx", "pages", "txt", "rtf"],
        "diagram": ["drawio", "vsdx", "graffle", "key", "pdf"],
        "drawing": ["svg", "ai", "dwg"],
        "report": ["pdf", "ppt", "pptx", "keynote"],
    }
    return file_types


def _featured_type(id: str, type: str) -> str:
    supported_types = _supported_file_types().keys()
    if type not in supported_types:
        raise ValueError("type must be one of the following: {supported_types}")
    structure = _load_structure_or_404(id)
    return structure.get("files", {}).get("featured", {}).get(type, "")


@file_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["file_catalogue"] = _catalogue_data
    state.app.jinja_env.globals["file_supported_types"] = _supported_file_types
    state.app.jinja_env.globals["file_featured_type"] = _featured_type


# featured
def _set_feature_type(document, form, type):
    if type not in _supported_file_types().keys():
        abort(404)
    selected_value = form.get(f"featured_{type}")
    selected_file = None
    for file in document["uploads"]:
        if file["stored_name"] == selected_value and file["type"] == type:
            selected_file = file
            break
    if not selected_file:
        abort(404, "No file found of the selected type and name")
    if "featured" not in document:
        document["featured"] = {type: selected_value}
    else:
        document["featured"][type] = selected_value


@file_bp.route("/<id>/featured/<type>", methods=["POST"])
@authenticate_request("ims-files-featured")
def featured(id, type):
    return _mutate_and_redirect(
        id,
        f"files.featured",
        lambda doc: _set_feature_type(doc, request.form, type),
        "files",
    )


# files
def _load_file_from_database(id: str, stored_name: str) -> dict:
    document = None
    for file in structure_collection().aggregate(
        [
            {"$match": {"_id": ObjectId(id)}},
            {"$project": {"_id": 0, "files": 1}},
            {"$unwind": {"path": "$files.uploads"}},
            {"$match": {"files.uploads.stored_name": stored_name}},
            {"$limit": 1},
        ]
    ):
        document = file["files"]["uploads"]
        break
    return document


def _file_access(id: str, stored_name: str, attachment: bool = False) -> Response:
    # check files exist in database and filesystem
    file = _load_file_from_database(id, stored_name)
    if not file:
        abort(404, "No file found in the database")
    file_path = safe_join(current_app.config["UPLOAD_FOLDER"], id, stored_name)
    if not os.path.exists(file_path):
        abort(404, "No file found in the filesystem")
    # return file request
    full_file_name = f"{file['filename']}.{file['extension']}"
    mimetype, _ = mimetypes.guess_type(full_file_name)
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        f"{id}/{stored_name}",
        mimetype=mimetype,
        as_attachment=attachment,
        download_name=full_file_name,
    )


@file_bp.route("/<id>/<stored_name>")
@authenticate_request("ims-files-view")
def file_view(id, stored_name):
    return _file_access(id, stored_name, attachment=False)


@file_bp.route("/<id>/<stored_name>/download")
@authenticate_request("ims-files-download")
def file_download(id, stored_name):
    return _file_access(id, stored_name, attachment=True)


# metadata
def _metadata_update(document, index, form):
    file = _resource_at(document, "uploads", index)
    file["filename"] = form.get("file_editor_name", "").strip()
    file["description"] = form.get("file_editor_description", "").strip()


@file_bp.route("/<id>/<int:index>", methods=["POST"])
@authenticate_request("ims-files-metadata-update")
def metadata_update(id, index):
    return _mutate_and_redirect(
        id,
        "files.uploads",
        lambda doc: _metadata_update(doc, index, request.form),
        "files",
    )


# files + metadata
@file_bp.route("/<id>/validate")
@authenticate_request("ims-files-exists")
def validate(id):
    filename = request.form.get("filename", "").strip()
    valid = False
    if id and len(filename) > 0:
        stored_name = secure_filename(filename)
        file = _load_file_from_database(id, stored_name)
        file_path = safe_join(current_app.config["UPLOAD_FOLDER"], id, stored_name)
        valid = not file and not os.path.exists(file_path)
    return jsonify({"valid": valid})


@file_bp.route("/<id>/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-files-remove")
def remove(id, index):
    file = _resource_at(_load_structure_or_404(id)["files"], "uploads", index)
    if not file:
        abort(404, "File missing in database")
    file_path = safe_join(current_app.config["UPLOAD_FOLDER"], id, file["stored_name"])
    if not os.path.exists(file_path):
        abort(404, "File missing in filesystem")
    try:
        os.remove(file_path)
    except Exception as e:
        current_app.logger.warning(f"Failed to remove file: {file_path}")
    return _mutate_and_redirect(
        id,
        "files.uploads",
        lambda doc: _remove_at(doc["uploads"], index),
        "files",
    )


@file_bp.route("/<id>", methods=["POST"])
@authenticate_request("ims-files-create")
def add(id):
    # ensure file
    file = request.files.get("file")
    if not file:
        abort(400, "Missing file")
    # get inputs
    structure = _load_structure_or_404(id)
    file_name = request.form.get("new_file_name").strip()
    file_description = request.form.get("new_file_description").strip()
    file_type = request.form.get("new_file_type").strip()
    # get extension
    upload_file_name = secure_filename(file.filename)
    _, extension = os.path.splitext(upload_file_name)
    extension_type = (
        extension[1:] if len(extension) > 0 and extension[0] == "." else extension
    )
    if extension_type not in _supported_file_types()[file_type]:
        abort(400, f"{extension_type} is not supported for {file_type}")
    # store file in filessytem
    structure_path = safe_join(
        current_app.config["UPLOAD_FOLDER"], str(structure["id"])
    )
    os.makedirs(structure_path, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}"
    while os.path.exists(safe_join(structure_path, stored_name)):
        stored_name = f"{uuid.uuid4().hex}"
    stored_path = safe_join(structure_path, stored_name)
    file.save(stored_path)
    # store metadata in database
    if "files" not in structure:
        structure["files"] = {"featured": {}, "uploads": []}
    elif "uploads" not in structure["files"]:
        structure["files"]["uploads"] = []
    structure["files"]["uploads"].append(
        {
            "stored_name": stored_name,
            "filename": file_name,
            "description": file_description,
            "extension": extension_type,
            "type": file_type,
            "uploaded_at": datetime_to_nanoseconds_since_epoch(
                datetime.datetime.now(datetime.timezone.utc)
            ),
            "size": os.path.getsize(stored_path),
        }
    )
    structure_collection().update_one(
        {"_id": ObjectId(id)}, {"$set": {"files": structure["files"]}}
    )
    return redirect(
        url_for(
            f"{request.blueprints[1 if len(request.blueprints) > 1 else 0]}.view",
            id=id,
            anchor="files",
        )
    )
