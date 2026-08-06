from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, request, redirect, render_template, url_for, abort, current_app, jsonify, send_from_directory
from werkzeug.utils import secure_filename
import uuid
import os

from pbshm.authentication import authenticate_request

from pbshm.ims.db import (
    config_collection,
    structure_asset_collection,
)

# Create the IMS Blueprint
structure_bp = Blueprint(
    "structures", __name__, url_prefix="/structures", template_folder="templates"
)


# ---------------------------------------------------------------------------
# Helpers shared across every sub-resource (segments, elements, metadata)
# ---------------------------------------------------------------------------

def _create_structure(structure_type_name, tag, name, owner, manager, zone, subtype, enabled, ):
    result = structure_asset_collection().insert_one(
        {
            "asset": {"tag": tag, "name": name, "owner": owner, "manager": manager, "zone": zone},
            "type": {"name": structure_type_name, "type": {"name": subtype}},
            "metadata": {},
            "segments": [],
            "status": enabled,
        }
    )
    return result.inserted_id


def _load_structure_type_or_404(structure_type_id):
    """Loads a full structure type document by id, aborting with 404 if it doesn't exist."""
    structure_type = next(
        config_collection().aggregate(
            [{"$match": {"_id": ObjectId(structure_type_id)}}, {"$limit": 1}]
        ),
        None,
    )
    if structure_type is None:
        abort(404)
    structure_type["id"] = structure_type["_id"]
    return structure_type


def _load_structure_or_404(id):
    """Loads a structure document by id, aborting with 404 if it doesn't exist."""
    structure = next(
        structure_asset_collection().aggregate(
            [{"$match": {"_id": ObjectId(id)}}, {"$limit": 1}]
        ),
        None,
    )
    if structure is None:
        abort(404)
    structure["id"] = structure["_id"]
    return structure


def _load_structure_type_for(structure):
    """Loads the full structure type document a structure is linked to, aborting with 404."""
    structure_type = next(
        config_collection().aggregate(
            [{"$match": {"name": structure["type"]["name"]}}, {"$limit": 1}]
        ),
        None,
    )
    if structure_type is None:
        abort(404)
    return structure_type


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


def _mutate_and_redirect(id, field_name, anchor, mutate):
    """Loads the structure, applies mutate(structure), persists structure[field_name],
    redirects back to the given pane anchor on the edit page."""
    structure = _load_structure_or_404(id)
    mutate(structure)
    structure_asset_collection().update_one(
        {"_id": ObjectId(id)}, {"$set": {field_name: structure[field_name]}}
    )
    return redirect(
        url_for(f"ims.{structure_bp.name}.edit", id=id, _anchor=anchor)
    )


# ---------------------------------------------------------------------------
# Metadata
# ---------------------------------------------------------------------------

def _update_metadata_field(structure, field, form):
    """Updates structure["metadata"][field["key"]] from form, if that field's tab was submitted."""
    # ensure key present
    metadata_key = f"metadata_{field["key"].lower().replace(" ", "-")}"
    if metadata_key not in form:
        return
    value = form.get(metadata_key, "").strip()
    # save value back into document
    key = field["key"]
    if field["type"] == "numeric":
        try:
            structure["metadata"][key] = float(value) if value else 0
        except ValueError:
            pass
    elif field["type"] == "bool":
        structure["metadata"][key] = True if value.lower() == "true" else False
    else:
        # field, dropdown, multiline, date all submit a plain string value
        structure["metadata"][key] = value


def _metadata_update(structure, structure_type, index, form):
    filter_keys = structure_type["tabs"][index]["metadata"] if index >= 0 else []
    for field in structure_type["metadata"]:
        if len(filter_keys) == 0 or field["key"] in filter_keys:
            _update_metadata_field(structure, field, form)


@structure_bp.route("/<id>/metadata", defaults={"index": -1}, methods=["POST"])
@structure_bp.route("/<id>/metadata/<int:index>", methods=["POST"])
@authenticate_request("ims-structures-edit")
def metadata_update(id, index):
    structure = _load_structure_or_404(id)
    structure_type = _load_structure_type_for(structure)
    _metadata_update(structure, structure_type, index, request.form)
    structure_asset_collection().update_one(
        {"_id": ObjectId(id)}, {"$set": {"metadata": structure["metadata"]}}
    )
    anchor = request.form.get("redirect_anchor", "overview")
    return redirect(
        url_for(f"ims.{structure_bp.name}.edit", id=id, _anchor=anchor)
    )


# ---------------------------------------------------------------------------
# Segments
# ---------------------------------------------------------------------------

def _segment_add(structure, form):
    name = form.get("segment_name", "").strip()
    key = "".join([c for c in name.lower() if c.isalnum()])
    if name:
        structure["segments"].append(
            {"key": key, "name": name, "elements": [], "critical": False}
        )


def _segment_update(structure, index, form):
    segment = _resource_at(structure, "segments", index)
    segment["name"] = form.get("segment_editor_name", "").strip()
    segment["component"] = form.get("segment_editor_component").strip()
    segment["critical"] = True if form.get("segment_editor_critical") == "true" else False


def _segment_element_add(structure, index, form):
    segment = _resource_at(structure, "segments", index)
    new_element = form.get("segment_editor_element_name", "").strip()
    if new_element:
        segment["elements"].append(new_element)


@structure_bp.route("/<id>/segments", methods=["POST"])
@authenticate_request("ims-structures-edit")
def segment_add(id):
    return _mutate_and_redirect(
        id, "segments", "overview", lambda doc: _segment_add(doc, request.form)
    )


@structure_bp.route("/<id>/segments/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-structures-edit")
def segment_remove(id, index):
    return _mutate_and_redirect(
        id, "segments", "overview", lambda doc: _remove_at(doc["segments"], index)
    )


@structure_bp.route("/<id>/segments/<int:index>", methods=["POST"])
@authenticate_request("ims-structures-edit")
def segment_update(id, index):
    return _mutate_and_redirect(
        id,
        "segments",
        "overview",
        lambda doc: _segment_update(doc, index, request.form),
    )


@structure_bp.route("/<id>/segments/<int:index>/elements", methods=["POST"])
@authenticate_request("ims-structures-edit")
def segment_element_add(id, index):
    return _mutate_and_redirect(
        id,
        "segments",
        "overview",
        lambda doc: _segment_element_add(doc, index, request.form),
    )


@structure_bp.route(
    "/<id>/segments/<int:index>/elements/<int:value_index>/remove", methods=["POST"]
)
@authenticate_request("ims-structures-edit")
def segment_element_remove(id, index, value_index):
    return _mutate_and_redirect(
        id,
        "segments",
        "overview",
        lambda doc: _remove_at(_resource_at(doc, "segments", index)["elements"], value_index),
    )

# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------



def _file_update(structure, index, form):
    file = _resource_at(structure, "files", index)
    file["filename"] = form.get("file_editor_name", "").strip()
    file["description"] = form.get("file_editor_description", "").strip()

@structure_bp.route("/<id>/files/<int:index>", methods=["POST"])
@authenticate_request("ims-structures-edit")
def file_update(id, index):
    return _mutate_and_redirect(
        id,
        "files",
        "files",
        lambda doc: _file_update(doc, index, request.form),
    )

@structure_bp.route("/<id>/files/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-structures-edit")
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




@structure_bp.route("/check-file/<id>", methods=["POST"])
@authenticate_request("ims-structures-edit")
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
    existing = structure_asset_collection().find_one(
        {"_id": ObjectId(id), 'files.filename': safe_filename},
        {'_id': 1}  # We only need to know if it exists
    )
    
    exists = existing is not None
    return jsonify({'exists': exists})

@structure_bp.route("/download/<id>/<stored_name>", methods=["GET"])
@authenticate_request("ims-structures-edit")
def download(id, stored_name):
    """
    Handles file download for a structure. Returns the file as an attachment.
    """
    
    # Build the folder path: instance/uploads/<id>/
    folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], id)
    
    # Full path to the stored file
    file_path = os.path.join(folder_path, stored_name)

    # Verify that this stored_name exists in the document's files array
    doc = structure_asset_collection().find_one(
        {'_id': ObjectId(id), 'files.stored_name': stored_name}
    )
    if not doc:
        abort(404, description="File not found for this document.")
    
    if not os.path.exists(file_path):
        abort(404, description="File not found.")

    file_name = next((f['filename'] for f in doc['files'] if f['stored_name'] == stored_name), None)
    
    return send_from_directory(folder_path, stored_name, as_attachment=True,download_name=file_name)



@structure_bp.route("/upload/<id>", methods=["POST"])
@authenticate_request("ims-structures-edit")
def upload(id):
    """
    Handles file uploads for a structure. Saves the file to the server and updates the structure's metadata in MongoDB.
    If a file with the same original filename already exists, it will be replaced.
    """

    structure_data = _load_structure_or_404(id)
    #structure_type_data = _load_structure_type_for(structure_data)

    file = request.files.get("file")
    description = request.form.get("description", "")

    print(f"Received file: {file.filename}, description: {description}")
    print(f"File size: {file.content_length}")
    print(f"id: {id}")

    # Secure and generate unique filename
    original_filename = secure_filename(file.filename)
    # Optionally add a UUID to avoid overwriting
    unique_id = uuid.uuid4().hex
    stored_filename = f"{unique_id}_{original_filename}"

    print(f"Storing file as: {stored_filename}")
    print(f"Original filename: {original_filename}")
    print(f"Structure ID: {id}")
    
    # Build the folder path: instance/uploads/<id>/
    folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], id)

    print(f"Storing file at: {folder_path}/{stored_filename}")
    os.makedirs(folder_path, exist_ok=True)

    # Full path to save the file
    new_file_path = os.path.join(folder_path, stored_filename)
    file.save(new_file_path)

    # Check if this document already has a file with this original name
    existing_doc = structure_asset_collection().find_one(
        {"_id": ObjectId(id), 'files.filename': original_filename},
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
        structure_asset_collection().update_one(
            {"_id": ObjectId(id)},
            {"$pull": {"files": {"filename": original_filename}}}
        )
    
    # --- Prepare new metadata ---
    new_meta = {
        'filename': original_filename,
        'stored_name': stored_filename,
        'description': description,
        'uploaded_at': datetime.now(timezone.utc),
        'size': os.path.getsize(new_file_path)
    }

    if 'files' not in structure_data:
        structure_asset_collection().update_one(
            {"_id": ObjectId(id)}, {"$set": {"files": [new_meta]}}
        )
    else:
        structure_asset_collection().update_one(
            {"_id": ObjectId(id)}, {"$push": {"files": new_meta}}
        )


    anchor = request.form.get("redirect_anchor", "files")
    return redirect(
        url_for(f"ims.{structure_bp.name}.edit", id=id, _anchor=anchor)
    )



# ---------------------------------------------------------------------------
# Catalogue, structure add/remove, view & edit (overview)
# ---------------------------------------------------------------------------

@structure_bp.route("/catalog/<structure_type_id>")
@structure_bp.route("/catalog/")
@authenticate_request("ims-structures-catalog")
def catalogue(structure_type_id=None):
    """Returns the catalogue/list page for structures, optionally scoped to a structure type."""
    structure_type = (
        _load_structure_type_or_404(structure_type_id) if structure_type_id else None
    )
    match_dict = {"type.name": structure_type["name"]} if structure_type else {}

    data = []
    for structure in structure_asset_collection().aggregate(
        [
            {"$match": match_dict},
            {
                "$project": {
                    "_id": 0,
                    "id": "$_id",
                    "name": 1,
                    "type.name": 1,
                    "type.type.name": 1,
                    "asset": 1,
                    "segments_count": {"$size": "$segments"},
                    "status": 1,
                }
            },
            {"$sort": {"name": 1}},
        ]
    ):
        data.append(structure)

    available_structure_types = None
    if structure_type is None:
        available_structure_types = list(
            config_collection().aggregate(
                [
                    {"$match": {"type": "structure"}},
                    {"$project": {"_id": 0, "id": "$_id", "name": 1}},
                    {"$sort": {"name": 1}},
                ]
            )
        )

    return render_template(
        f"{structure_bp.name}/catalogue.html",
        data=data,
        structure_type=structure_type,
        struct_type_id=structure_type_id,
        available_structure_types=available_structure_types,
    )


@structure_bp.route("/<id>/remove", methods=["POST"])
@authenticate_request("ims-structures-edit")
def remove(id):
    structure_asset_collection().delete_one({"_id": ObjectId(id)})
    return redirect(url_for(f"ims.{structure_bp.name}.catalogue"))


@structure_bp.route("/<id>")
@authenticate_request("ims-structures-view")
def view(id):
    structure_data = _load_structure_or_404(id)
    structure_type_data = _load_structure_type_for(structure_data)
    structure_type_data["sections"] = [
        [
            {
                "name": "Overview",
                "type": "custom",
                "template": "structures/widgets/overview.html",
                "order": 0,
            },
            {
                "name": "Files",
                "type": "custom",
                "template": "structures/widgets/files.html",
                "order": 1,
            },
        ],
        structure_type_data["tabs"],
    ]
    return render_template(
        f"{structure_bp.name}/view.html",
        id=id,
        structure = structure_data,
        structure_type = structure_type_data,
    )


@structure_bp.route("/edit/", defaults={"id": None}, methods=["GET", "POST"])
@structure_bp.route("/<id>/edit", methods=["GET", "POST"])
@authenticate_request("ims-structures-edit")
def edit(id):
    """Returns the Overview/segments/metadata editor for a structure.

    When id is None this is the "new structure" state: only the Overview tab is
    usable (the template hides everything else until id is set), and its first
    save creates the structure and redirects to its real edit URL.
    """

    # ensure valid paramters
    if id is None:
        if not request.args.get("structure_type_id"):
            return redirect(url_for(f"ims.{structure_bp.name}.catalogue"))
        structure_data = {}
        structure_type_data = _load_structure_type_or_404(request.values.get("structure_type_id"))
    else:
        structure_data = _load_structure_or_404(id)
        structure_type_data = _load_structure_type_for(structure_data)
        # map data in other sections
        structure_data["asset"]["subtype"] = structure_data["type"]["type"]["name"] if "name" in structure_data["type"]["type"] else ""
        structure_data["asset"]["status"] = structure_data["status"] if "status" in structure_data else None

    if request.method == "POST":

        # acquire inputs
        tag = request.form.get("asset_tag")
        name = request.form.get("asset_name")
        owner = request.form.get("asset_owner")
        manager = request.form.get("asset_manager")
        zone = request.form.get("asset_zone")
        subtype = request.form.get("asset_subtype")
        status = request.form.get("asset_status")

        # create
        if id is None:
            new_id = _create_structure(
                structure_type_data["name"], tag, name, owner, manager, zone, subtype, status
            )
            return redirect(
                url_for(f"ims.{structure_bp.name}.edit", id=new_id, _anchor="overview")
            )
        
        # update
        structure_asset_collection().update_one(
            {"_id": ObjectId(id)},
            {
                "$set": {
                    "asset": {"tag": tag, "name": name, "owner": owner, "manager": manager, "zone": zone},
                    "type.type": {"name": None if subtype in (None, "None") else subtype},
                    "status": status
                }
            },
        )
        return redirect(
            url_for(f"ims.{structure_bp.name}.edit", id=id, _anchor="overview")
        )

    return render_template(
        f"{structure_bp.name}/edit.html",
        id=id,
        structure=structure_data,
        structure_type=structure_type_data,
    )
