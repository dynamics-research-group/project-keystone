from datetime import datetime, timezone
import mimetypes

from bson import ObjectId
from flask import Blueprint, request, redirect, render_template, url_for, abort, current_app, jsonify, send_from_directory
from werkzeug.utils import secure_filename
import uuid
import os

from pbshm.authentication import authenticate_request

from pbshm.ims.db import structure_collection

# Create the Files Blueprint
file_bp = Blueprint(
    "files", __name__, url_prefix="/files", template_folder="templates"
)

# ---------------
# Helper methods
# ---------------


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

# ---------------------------------------------------------------------------
# widget methods
# ---------------------------------------------------------------------------

@file_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["files_catalogue"] = _catalogue_data
    state.app.jinja_env.globals["files_file_types"] = _file_type_list
    state.app.jinja_env.globals["primary_image"] = _get_primary_image
    state.app.jinja_env.globals["primary_diagram"] = _get_primary_diagram

def _catalogue_data(structure_id: str = None) -> list[dict]:
    structure = None
    if structure_id is not None:
        structure = _load_structure_or_404(id=structure_id)

    data = []
    for struct in structure_collection().aggregate(
        ([{"$match": {"asset.name": structure["asset"]["name"]}}] if structure else [])
        + [
            {
                "$project": {
                    "_id": 0,
                    "files": 1,
                    
                }
            },
            {"$limit": 1},
        ]
    ):
        for file in struct.get("files", []):
            data.append(file)
    return data


def _file_type_list() -> list[dict]:
    file_types = {
        "image": ["jpg", "jpeg", "png", "gif", "bmp", "tiff"],
        "document": ["pdf", "doc", "docx", "pages", "txt", "rtf"],
        "diagram": ["drawio", "vsdx", "graffle", "key", "pdf"],
        "drawing": ["svg", "ai", "dwg"],
        "report": ["pdf", "ppt", "pptx", "keynote"]
    }
    return file_types

def _get_primary_image(structure_id: str = None) -> str:
    structure = None
    if structure_id is not None:
        structure = _load_structure_or_404(id=structure_id)
    return structure['asset'].get("primary_image", "")

def _get_primary_diagram(structure_id: str = None) -> str:
    structure = None
    if structure_id is not None:
        structure = _load_structure_or_404(id=structure_id)
    return structure['asset'].get("primary_diagram", "")

# ---------------------------------------------------------------------------
# Helpers functions
# ---------------------------------------------------------------------------


def _mutate_and_redirect(id, field_name, anchor, mutate):
    """Loads the structure, applies mutate(structure), persists structure[field_name],
    redirects back to the given pane anchor on the edit page."""
    structure = _load_structure_or_404(id)
    mutate(structure)
    structure_collection().update_one(
        {"_id": ObjectId(id)}, {"$set": {field_name: structure[field_name]}}
    )
    return redirect(
        url_for(f"{request.blueprints[1 if len(request.blueprints) > 1 else 0]}.edit", id=id, _anchor=anchor)
    )

def _allowed_file(filename, allowed_extensions):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions


# ---------------------------------------------------------------------------
# Primary Image/diagram
# ---------------------------------------------------------------------------

def _set_primary_image(structure, form):
    new_primary_image = form.get("primary_image", "").strip()
    # Find the first file matching the stored_name
    file_obj = next(
        (f for f in structure['files'] if f['stored_name'] == new_primary_image), 
        None
    )

    # Safely check if it exists and its type is NOT 'image'
    if file_obj is not None and file_obj.get('type') != 'image':
        # Your logic here
        print("Not an image")
        abort(404, description="Not an image.")
    asset_data = structure['asset']
    asset_data["primary_image"] = new_primary_image

def _set_primary_diagram(structure, form):
    new_primary_diagram = form.get("primary_diagram", "").strip()
    # Find the first file matching the stored_name
    file_obj = next(
        (f for f in structure['files'] if f['stored_name'] == new_primary_diagram), 
        None
    )

    # Safely check if it exists and its type is NOT 'diagram'
    if file_obj is not None and file_obj.get('type') != 'diagram':
        # Your logic here
        print("Not a diagram")
        abort(404, description="Not a diagram.")
    asset_data = structure['asset']
    asset_data["primary_diagram"] = new_primary_diagram

@file_bp.route("/<id>/set-primary-image", methods=["POST"])
@authenticate_request("ims-files")
def set_primary_image(id):
    anchor = request.form.get("active_tab", "files")
    return _mutate_and_redirect(
        id,
        "asset",
        anchor, 
        lambda doc: _set_primary_image(doc, request.form),
    )

@file_bp.route("/<id>/set-primary-diagram", methods=["POST"])
@authenticate_request("ims-files")
def set_primary_diagram(id):
    anchor = request.form.get("active_tab", "files")
    return _mutate_and_redirect(
        id,
        "asset",
        anchor, 
        lambda doc: _set_primary_diagram(doc, request.form),
    )

@file_bp.route("/<id>/<stored_name>/view", methods=["GET"])
@authenticate_request("ims-files")
def view(id, stored_name):
    """
    Handles file viewing for a structure. Returns the file as an viewable image.
    """
    # Build the folder path: instance/uploads/<id>/
    folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], id)
    # Full path to the stored file
    file_path = os.path.join(folder_path, stored_name)
    # Verify that this stored_name exists in the document's files array
    doc = structure_collection().find_one(
        {'_id': ObjectId(id), 'files.stored_name': stored_name}
    )
    if not doc:
        abort(404, description="File not found for this document.")
    if not os.path.exists(file_path):
        abort(404, description="File not found.")
    file_name = next((f['filename'] for f in doc['files'] if f['stored_name'] == stored_name), None)
    file_extension = next((f['original_extension'] for f in doc['files'] if f['stored_name'] == stored_name), None)
    mime_type, _ = mimetypes.guess_type(f"dummy.{file_extension}") if file_extension else (None, None)
    return send_from_directory(folder_path, stored_name,
                               download_name=file_name+"."+file_extension,
                               mimetype=mime_type)


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

def _file_update(structure, index, form):
    file = _resource_at(structure, "files", index)
    file["filename"] = form.get("file_editor_name", "").strip()
    file["description"] = form.get("file_editor_description", "").strip()

@file_bp.route("/<id>/<int:index>", methods=["POST"])
@authenticate_request("ims-files-update")
def file_update(id, index):
    return _mutate_and_redirect(
        id,
        "files",
        "files",
        lambda doc: _file_update(doc, index, request.form),
    )

@file_bp.route("/<id>/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-files-remove")
def file_remove(id, index):
    """
    Removes a file from the structure's files array and deletes the physical file from disk.
    """
    structure_data = _load_structure_or_404(id)
    stored_name = _resource_at(structure_data, "files", index)["stored_name"]
    folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], str(id))
    file_path = os.path.join(folder_path, stored_name)
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
        else:
            # Log warning but continue (might already be deleted manually)
            current_app.logger.warning(f"File not found on disk: {file_path}")
    except Exception as e:
        current_app.logger.error(f"Error deleting file {file_path}: {e}")

    return _mutate_and_redirect(
        id, "files", "files", lambda doc: _remove_at(doc["files"], index)
    )

@file_bp.route("/<id>/check", methods=["POST"])
@authenticate_request("ims-files-check")
def check_file(id):
    """
    Checks if a file with the same original filename already exists for the given structure.
    Returns a JSON response with {'exists': True/False}.
    """
    filename = request.form.get('filename', '').strip()
    if not id or not filename:
        return jsonify({'exists': False})
    # Secure the filename to match how it's stored in the DB
    safe_filename = secure_filename(filename)
    # Check if this document already has a file with this original name
    existing = structure_collection().find_one(
        {"_id": ObjectId(id), 'files.filename': safe_filename},
        {'_id': 1}  # We only need to know if it exists
    )
    exists = existing is not None
    return jsonify({'exists': exists})

@file_bp.route("/<id>/<stored_name>", methods=["GET"])
@authenticate_request("ims-files-download")
def download(id, stored_name):
    """
    Handles file download for a structure. Returns the file as an attachment.
    """
    # Build the folder path: instance/uploads/<id>/
    folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], id)
    # Full path to the stored file
    file_path = os.path.join(folder_path, stored_name)
    # Verify that this stored_name exists in the document's files array
    doc = structure_collection().find_one(
        {'_id': ObjectId(id), 'files.stored_name': stored_name}
    )
    if not doc:
        abort(404, description="File not found for this document.")
    if not os.path.exists(file_path):
        abort(404, description="File not found.")
    file_name = next((f['filename'] for f in doc['files'] if f['stored_name'] == stored_name), None)
    file_extension = next((f['original_extension'] for f in doc['files'] if f['stored_name'] == stored_name), None)
    return send_from_directory(folder_path, stored_name, as_attachment=True,
                               download_name=file_name+"."+file_extension)

@file_bp.route("/<id>/upload", methods=["POST"])
@authenticate_request("ims-files-upload")
def upload(id):
    """
    Handles file uploads for a structure. Saves the file to the server and updates the structure's metadata in MongoDB.
    If a file with the same original filename already exists, it will be replaced.
    """
    structure_data = _load_structure_or_404(id)
    file = request.files.get("file")
    file_name = request.form.get("new_file_name", "").strip()
    original_file_name = secure_filename(file.filename) if file else ""
    root, ext = os.path.splitext(original_file_name)
    description = request.form.get("new_file_description", "")
    file_type = request.form.get("new_file_type", "")
    anchor = request.form.get("redirect_anchor", "files")
    # lookup file extension from type
    extensions = _file_type_list().get(file_type, [])
    # server validate file type from extension
    if not _allowed_file(file.filename, extensions):
        print(f"File type not allowed: {file.filename} with type {file_type}")
        return redirect(
                url_for(f"{request.blueprints[1 if len(request.blueprints) > 1 else 0]}.edit", id=id, _anchor=anchor)
            )   
    # Secure and generate unique filename
    original_filename = secure_filename(file.filename)
    # Optionally add a UUID to avoid overwriting
    unique_id = uuid.uuid4().hex
    stored_filename = f"{unique_id}"
    # Enusre upload directory exists
    upload_path = current_app.config['UPLOAD_FOLDER']
    os.makedirs(upload_path, exist_ok=True)
    # Build the folder path: instance/uploads/<id>/
    folder_path = os.path.join(upload_path, id)
    os.makedirs(folder_path, exist_ok=True)
    # Full path to save the file
    new_file_path = os.path.join(folder_path, stored_filename)
    # check file exists in file system
    counter = 1
    # in the unlikely event of a collision, append a counter to the stored filename
    while os.path.exists(new_file_path):
        new_file_path = os.path.join(folder_path, stored_filename+f"_{counter}")
        counter += 1
    # ensure updated file name is stored
    stored_filename = os.path.basename(new_file_path)
    file.save(new_file_path)
    # Check if this document already has a file with this original name
    existing_doc = structure_collection().find_one(
        {"_id": ObjectId(id), 'files.filename': file_name},
        {'files.$': 1}  # Project only the matching array element
    )
    # --- If it exists, delete the old file and its metadata ---
    if existing_doc and 'files' in existing_doc and len(existing_doc['files']) > 0:
        old_meta = existing_doc['files'][0]
        old_stored_name = old_meta['stored_name']
        old_file_path = os.path.join(folder_path, old_stored_name)
        # Delete the old physical file (ignore if it doesn't exist)
        if os.path.exists(old_file_path):
            os.remove(old_file_path)
        # Remove the old metadata from MongoDB
        structure_collection().update_one(
            {"_id": ObjectId(id)},
            {"$pull": {"files": {"filename": file_name}}}
        )
    # --- Prepare new metadata ---
    new_meta = {
        'filename': file_name,
        'stored_name': stored_filename,
        'original_extension': ext.lstrip('.').lower(),
        'description': description,
        'type': file_type,
        'uploaded_at': datetime.now(timezone.utc),
        'size': os.path.getsize(new_file_path)
    }
    if 'files' not in structure_data:
        structure_collection().update_one(
            {"_id": ObjectId(id)}, {"$set": {"files": [new_meta]}}
        )
    else:
        structure_collection().update_one(
            {"_id": ObjectId(id)}, {"$push": {"files": new_meta}}
        )

    return redirect(
        url_for(f"{request.blueprints[1 if len(request.blueprints) > 1 else 0]}.edit", id=id, _anchor=anchor)
    )