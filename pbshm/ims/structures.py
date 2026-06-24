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


def default_document(structure_type):
    """
    Returns an empty structure json data given the structure type json and ObjectID

    Args:
        structure_type: The json object describing the structure type to be used template for
        this structure
        id: Mongodb object id string for the structure type

    Return:
        json: The empty structure json

    """
    new_structure = {
        # "structure_type": structure_type_id, # currently used a linking unique key
        "asset": {
            "tag": None,
            "name": None,
            "owner": None,
            "manager": None,
            "zone": None,
        },
        "models": {},
        "type": {"name": structure_type["name"], "type": {"name": None}},
        "metadata": {},
        "segments": [],
        "enabled": True,
    }
    metadata_dict = {}
    for metadata in structure_type["metadata"]:
        if metadata["type"] == "field":
            metadata_dict[metadata["key"]] = ""
        elif metadata["type"] == "numeric":
            if len(metadata["values"]) > 1:
                metadata_dict[metadata["key"]] = metadata["values"][
                    0
                ]  # zero index is minimum value
            else:
                metadata_dict[metadata["key"]] = None
        elif metadata["type"] == "dropdown":
            if len(metadata["values"]) > 1:
                metadata_dict[metadata["key"]] = metadata["values"][
                    0
                ]  # zero index first value
            else:
                metadata_dict[metadata["key"]] = None
        elif metadata["type"] == "bool":
            metadata_dict[metadata["key"]] = False
        elif metadata["type"] == "multiline":
            metadata_dict[metadata["key"]] = ""
        elif metadata["type"] == "date":
            metadata_dict[metadata["key"]] = None
        elif metadata["type"] == "checkboxes":
            metadata_dict[metadata["key"]] = []
        # end of metadata type switch
    new_structure["metadata"] = metadata_dict
    return new_structure


@structure_bp.route("/catalog/<structure_type_id>", methods=["GET", "POST"])
@structure_bp.route("/catalog/", methods=["GET", "POST"])
@authenticate_request("ims-structures-catalog")
def catalogue(structure_type_id=None):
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
    if structure_type_id is not None:
        structure_type = next(
            config_collection().aggregate(
                [
                    {"$match": {"_id": ObjectId(structure_type_id)}},
                    {
                        "$project": {
                            "_id": 0,
                            "id": "$_id",
                            "name": 1,
                            "metadata": 1,
                            "type.name": 1,
                        }
                    },
                    {"$limit": 1},
                ]
            ),
            None,
        )

        if structure_type is None:
            return "Error: Structure type not found", 404

    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            new_name = request.form.get("new_name", "").strip()

            # create empty structure based on structure type
            new_empty_structure = default_document(structure_type)
            new_empty_structure["asset"]["name"] = new_name
            # add the structure type to
            structure_asset_collection().insert_one(new_empty_structure)
        elif action == "remove":
            struct_id = request.form.get("struct_id")
            structure_asset_collection().delete_one({"_id": ObjectId(struct_id)})
    # having performed any updates, we now check the updated list
    data = []

    # print(structure_type)

    if structure_type_id is None:
        match_dict = {}
        structure_type = None
    else:
        match_dict = {
            # "structure_type": structure_type_id
            "type.name": structure_type["name"]
        }

    for structure in structure_asset_collection().aggregate(
        [
            {"$match": match_dict},
            {
                "$project": {
                    "_id": 0,
                    "id": "$_id",
                    "name": 1,
                    # "descriptor": 1,
                    "type.name": 1,
                    "type.type.name": 1,
                    "asset": 1,
                    # "model_count": {"$size": "$models.key"},
                    "segments_count": {"$size": "$segments"},
                    "enabled": 1,
                }
            },
            {"$sort": {"name": 1}},
        ]
    ):
        data.append(structure)

    return render_template(
        f"{structure_bp.name}/catalogue.html",
        data=data,
        structure_type=structure_type,
        struct_type_id=structure_type_id,  # if None will make generic catalog of all structures
    )


@structure_bp.route("/view/<structure_type_id>/<structure_id>", methods=["GET", "POST"])
@structure_bp.route("/view/<structure_id>", methods=["GET", "POST"])
@authenticate_request("ims-structures-view")
def view(structure_id, structure_type_id=None):
    """Return a Flask template to a View page for an individual Structure in the database.

    Args:
        type_id (MongoDB objectID string): The ID string of the structure type which links
        all similar structures

    Return:
        str: the rendered HTML context for the view structures page

    """
    # if request.method == 'POST':

    # get the data from the individual structure first.
    structure_data = next(
        structure_asset_collection().aggregate(
            [{"$match": {"_id": ObjectId(structure_id)}}, {"$limit": 1}]
        ),
        None,
    )

    # get the data from the structure type.
    structure_type_data = next(
        config_collection().aggregate(
            [
                {
                    "$match": {
                        # "_id": ObjectId(structure_type_id)
                        "name": structure_data["type"]["name"]
                    }
                },
                {"$limit": 1},
            ]
        ),
        None,
    )

    return render_template(
        f"{structure_bp.name}/view.html",
        structure_data=structure_data,
        structure_type_data=structure_type_data,
    )


@structure_bp.route("/edit/<structure_type_id>/<structure_id>", methods=["GET", "POST"])
@structure_bp.route("/edit/<structure_id>", methods=["GET", "POST"])
@authenticate_request("ims-structures-edit")
def edit(structure_id, structure_type_id=None):
    """Return a Flask template to a View page for an individual Structure in the database.

    Args:
        type_id (MongoDB objectID string): The ID string of the structure type which links
        all similar structures

    Return:
        str: the rendered HTML context for the view structures page

    """
    # note perform last button click before checking updated list
    if request.method == "POST":

        # most of the actions will require the current data to be loaded first, and when we use this function for
        # creating a new structure, we will create a new empty structure based on the structure.
        current_structure_data = next(
            structure_asset_collection().aggregate(
                [{"$match": {"_id": ObjectId(structure_id)}}, {"$limit": 1}]
            ),
            None,
        )

        action = request.form.get("action")
        tab_sender = request.form.get("tab")
        if action == "update":
            if tab_sender == "overview":
                current_structure_data["enabled"] = (
                    request.form.get("structure_enabled") == "required"
                )
                for asset_attr in current_structure_data["asset"].keys():
                    current_structure_data["asset"][asset_attr] = request.form.get(
                        asset_attr
                    )
                subtype_selected_option = request.form.get("subtype_selected_option")
                current_structure_data["type"]["type"]["name"] = subtype_selected_option

            else:
                # metadata tabs here, so need tab data from type
                structure_type_data = next(
                    config_collection().aggregate(
                        [
                            {"$match": {"name": current_structure_data["type"]["name"]}},
                            {"$limit": 1},
                        ]
                    ),
                    None,
                )
                for tab in structure_type_data["tabs"]:
                    if tab_sender == "metadata-tab-"+tab['name'] and tab['type'] == 'metadata':
                        for metadata_key in tab["metadata"]:
                            metadata = next(
                                (item for item in structure_type_data["metadata"] if item["key"] == metadata_key),
                                None
                            )
                            if metadata["type"] == "field":
                                current_structure_data["metadata"][metadata["key"]] = request.form.get(
                                    metadata["key"]
                                )
                            elif metadata["type"] == "numeric":
                                value = request.form.get(metadata["key"])
                                if value:
                                    current_structure_data["metadata"][metadata["key"]] = float(
                                        value
                                    )
                                else:
                                    current_structure_data["metadata"][metadata["key"]] = None
                            elif metadata["type"] == "dropdown":
                                current_structure_data["metadata"][metadata["key"]] = request.form.get(
                                    metadata["key"]
                                )
                            elif metadata["type"] == "bool":
                                current_structure_data["metadata"][metadata["key"]] = (
                                    request.form.get(metadata["key"]) == "True"
                                )
                            elif metadata["type"] == "multiline":
                                current_structure_data["metadata"][metadata["key"]] = request.form.get(
                                    metadata["key"]
                                )
                            elif metadata["type"] == "date":
                                current_structure_data["metadata"][metadata["key"]] = request.form.get(
                                    metadata["key"]
                                )
                            elif metadata["type"] == "checkboxes":
                                current_structure_data["metadata"][metadata["key"]] = []
        elif action == "add_segment":
            new_segment_name = request.form.get("segment_name")
            critical_enabled = request.form.get("segment_critical") == "critical"
            current_structure_data["segments"].append(
                {
                    "name": new_segment_name,
                    "elements": [],
                    "critical": critical_enabled,
                }
            )
        elif action == "remove_segment":
            segment_index_to_remove = int(request.form.get("segment_index"))
            current_structure_data["segments"].pop(segment_index_to_remove)
        elif action == "update_segment":
            segment_index = int(request.form.get("segments_index_update"))
            segment_name = request.form.get("segment_name_update")
            critical_enabled = request.form.get("segment_critical_modal") == "critical"
            current_structure_data["segments"][segment_index]["name"] = segment_name
            current_structure_data["segments"][segment_index][
                "critical"
            ] = critical_enabled
        elif action == "add_element":
            segment_index = int(request.form.get("segments_index"))
            new_element_value = request.form.get("new_elenment_name")
            current_structure_data["segments"][segment_index]["elements"].append(
                new_element_value
            )
        elif action == "remove_element":
            segment_index = int(request.form.get("segmentdata_index"))
            element_index = int(request.form.get("value_index"))
            current_structure_data["segments"][segment_index]["elements"].pop(
                element_index
            )

        # lastly update the current structure data in the database with the new changes
        structure_asset_collection().update_one(
            {"_id": ObjectId(structure_id)}, {"$set": current_structure_data}
        )

    #######################
    # get the data from the individual structure first
    structure_data = next(
        structure_asset_collection().aggregate(
            [
                {"$match": {"_id": ObjectId(structure_id)}},
                {
                    "$project": {
                        "_id": 0,
                        "id": "$_id",
                        "name": 1,
                        "asset": 1,
                        "metadata": 1,
                        "type.name": 1,
                        "type.type.name": 1,
                        "segments": 1,
                        "enabled": 1,
                    }
                },
                {"$limit": 1},
            ]
        ),
        None,
    )
    # get the data from the structure type. updated
    structure_type_data = next(
        config_collection().aggregate(
            [
                {
                    "$match": {
                        # "_id": ObjectId(structure_type_id)
                        "name": structure_data["type"]["name"]
                    }
                },
                {
                    "$project": {
                        "_id": 0,
                        "id": "$_id",
                        "name": 1,
                        "zones": 1,
                        "sub_types": 1,
                        "metadata": 1,
                        "tabs": 1,
                    }
                },
                {"$limit": 1},
            ]
        ),
        None,
    )

    #######################

    return render_template(
        f"{structure_bp.name}/edit.html",
        structure_data=structure_data,
        structure_type_data=structure_type_data,
    )
