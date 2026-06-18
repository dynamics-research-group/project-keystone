from bson import ObjectId
from flask import Blueprint, request, render_template

from pbshm.authentication import authenticate_request

from pbshm.ims.db import (
    config_collection,
    structure_asset_collection,
)

# Create the IMS Blueprint
structure_bp = Blueprint(
    "structures", __name__, url_prefix="/structures", template_folder="templates"
)


def default_document(structure_type, structure_type_id):
    """
    Returns an empty structure json data given the structure type json and ObjectID

    Args:
        structure_type: The json object describing the structure type to be used template for
        this structure
        id: Mongodb object id string for the structure type

    Return:
        json: The empty structure json

    """
    # add common fields to the new structure json
    new_structure = {
        "type": structure_type_id,
        "descriptor": None,
        "zone": None,
        "sub_types": [],
    }
    for metadata in structure_type["metadata"]:
        if metadata["type"] == "field":
            new_structure[metadata["key"]] = ""
        elif metadata["type"] == "numeric":
            if len(metadata["values"]) > 1:
                new_structure[metadata["key"]] = metadata["values"][
                    0
                ]  # zero index is minimum value
            else:
                new_structure[metadata["key"]] = None
        elif metadata["type"] == "dropdown":
            if len(metadata["values"]) > 1:
                new_structure[metadata["key"]] = metadata["values"][
                    0
                ]  # zero index first value
            else:
                new_structure[metadata["key"]] = None
        elif metadata["type"] == "bool":
            new_structure[metadata["key"]] = False
        elif metadata["type"] == "multiline":
            new_structure[metadata["key"]] = ""
        elif metadata["type"] == "date":
            new_structure[metadata["key"]] = None
        # end of metadata type switch
    return new_structure


@structure_bp.route("/catalog/<structure_type_id>", methods=["GET", "POST"])
@authenticate_request("ims-structures-catalog")
def catalogue(structure_type_id):
    """Return a Flask template to a catalogue/list page for individual Structures in the database.

    The function allow for interactions with the given set of structures, given the ID of their
     type.

    This includes:
        -adding a new structure
        -removing an existing structure

    Args:
        id (MongoDB objectID string): The ID string of the structure type which links all similar
                                        structures

    Return:
        str: the rendered HTML context for the view structures page

    """

    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            new_name = request.form.get("new_name", "").strip()
            # get the structure type json
            for structure in config_collection().aggregate(
                [
                    {"$match": {"_id": ObjectId(structure_type_id)}},
                    {
                        "$project": {
                            "name": 1,
                            "metadata": 1,
                        }
                    },
                    {"$limit": 1},
                ]
            ):
                data = {
                    "id": str(structure["_id"]),
                    "name": structure["name"],
                    "metadata": structure["metadata"],
                }
            # create empty structure based on structure type
            new_empty_structure = default_document(data, structure_type_id)
            new_empty_structure["name"] = new_name
            # add the structure type to
            structure_asset_collection().insert_one(new_empty_structure)
        elif action == "remove":
            struct_id = request.form.get("struct_id")
            structure_asset_collection().delete_one({"_id": ObjectId(struct_id)})
    # having performed any updates, we now check the updated list
    data = []

    for structure in structure_asset_collection().aggregate(
        [
            {"$match": {"type": structure_type_id}},
            {
                "$project": {
                    "name": 1,
                    "descriptor": 1,
                    "zone": 1,
                    "sub_types.name": 1,
                }
            },
            {"$sort": {"name": 1}},
        ]
    ):
        if "name" in structure:
            #data.append({"id": structure["_id"], "name": structure["name"]})
            data.append(structure)
        else:
            #data.append({"id": structure["_id"], "name": "No_Name"})
            structure["name"] = "No_Name"
            data.append(structure)
    return render_template(
        f"{structure_bp.name}/catalogue.html", data=data, id=structure_type_id
    )


@structure_bp.route("/view/<structure_type_id>/<structure_id>", methods=["GET", "POST"])
@authenticate_request("ims-structures-view")
def view(structure_type_id, structure_id):
    """Return a Flask template to a View page for an individual Structure in the database.

    Args:
        type_id (MongoDB objectID string): The ID string of the structure type which links
        all similar structures

    Return:
        str: the rendered HTML context for the view structures page

    """
    # if request.method == 'POST':

    # get the data from the structure type.
    structure_type_data = next(
        config_collection().aggregate(
            [{"$match": {"_id": ObjectId(structure_type_id)}}, {"$limit": 1}]
        ),
        None,
    )
    # get the data from the individual structure.
    structure_data = next(
        structure_asset_collection().aggregate(
            [{"$match": {"_id": ObjectId(structure_id)}}, {"$limit": 1}]
        ),
        None,
    )

    return render_template(
        f"{structure_bp.name}/view.html",
        structure_data=structure_data,
        structure_type_data=structure_type_data,
    )


@structure_bp.route("/edit/<structure_type_id>/<structure_id>", methods=["GET", "POST"])
@authenticate_request("ims-structures-edit")
def edit(structure_type_id, structure_id):
    """Return a Flask template to a View page for an individual Structure in the database.

    Args:
        type_id (MongoDB objectID string): The ID string of the structure type which links
        all similar structures

    Return:
        str: the rendered HTML context for the view structures page

    """
    # if request.method == 'POST':

    #######################

    # get the data from the structure type.
    structure_type_data = next(
        config_collection().aggregate(
            [{"$match": {"_id": ObjectId(structure_type_id)}}, {"$limit": 1}]
        ),
        None,
    )
    # get the data from the individual structure.
    structure_data = next(
        structure_asset_collection().aggregate(
            [{"$match": {"_id": ObjectId(structure_id)}}, {"$limit": 1}]
        ),
        None,
    )

    #######################

    return render_template(
        f"{structure_bp.name}/edit.html",
        structure_data=structure_data,
        structure_type_data=structure_type_data,
    )
