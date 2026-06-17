import json

from flask import Blueprint, request, redirect, render_template, url_for
from bson import ObjectId
from pbshm.authentication import authenticate_request

from pbshm.ims.db import config_collection

# Create the IMS Blueprint
structure_type_bp = Blueprint(
    "structure_types", __name__, url_prefix="/types", template_folder="templates"
)


def default_document():
    """
    Returns an empty structure type json data

    Return:
        json: The empty structure type json

    """
    return {
        "type": "structure",
        "name": "",
        "sub_types": [],
        "zones": [],
        "metadata": [],
        "tabs": [],
        "inspections": {},
    }


@structure_type_bp.route("/catalog", methods=["GET", "POST"])
@authenticate_request("ims-structure-types-catalog")
def catalogue():
    """Return a Flask template to a List page for Structure types in the database.

    The function allow for interactions with the given the set of structures types in
    the database

    This includes:
        -adding a new structure

    Return:
        str: the rendered HTML context for the list structures types page

    """
    # note perform last button click before checking updated list
    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            new_name = request.form.get("new_name", "").strip()
            new_structure_type = default_document()
            new_structure_type["name"] = new_name

            config_collection().insert_one(new_structure_type)

        elif action == "remove":
            id = request.form.get("struct_type_id")

            config_collection().delete_one({"_id": ObjectId(id)})

    # get the list of structure types from database to pass to page
    data = []
    for structure in config_collection().aggregate(
        [
            {"$match": {"type": "structure"}},
            {
                "$project": {
                    "_id": 0,
                    "id": "$_id",
                    "name": 1,
                    "sub_types.name": 1,
                    "metadata_count": {"$size": "$metadata.key"},
                    "tabs.name": 1,
                    "inspections.types.name": 1,
                    "zones": 1,
                }
            },
            {"$sort": {"name": 1}},
        ]
    ):
        data.append(structure)

    return render_template(f"{structure_type_bp.name}/catalogue.html", data=data)


@structure_type_bp.route("/edit/", defaults={"id": None}, methods=["GET", "POST"])
@structure_type_bp.route("/edit/<id>", methods=["GET", "POST"])
@authenticate_request("ims-structure-types-edit")
def edit(id):
    """Return a Flask template to a Edit page for Structure types, given the id of the structure
    type in question.

    The function allow for interactions with the given set of structures, given the ID of their
     type.

    This includes:
        -adding a zone
        -removing a zone
        -clearing all zones
        -update decriptor and name
        -add a sub type
        -remove a sub type
        -clear all sub types
        -add metadata
        -remove metadata
        -clear all metadatas
        -add values to metadata with type dropdown
        -remove values to metadata with type dropdown
        -update metadata labels, and values use in type numeric for the min,max, and unit; in type
            date the value of the date format can be updated; in the dropdown types list of values
            the labels for the these values can be updated.
        -add a tab
        -remove a tab
        -clear all tabs
        -update the tab name
        -add metadata to the tabs of type metadata
        -remove metadata to the tabs of type metadata
        -sorting int he ability to move tabs up and down in the list

    Args:
        id (MongoDB objectID string): The ID string of the structure type which links all similar
                                        structures

    Return:
        str: the rendered HTML context for the view structures page

    """

    # dictionary defines names used internally and on page for metadata types
    metadata_type_switch = {
        "1": ["field", "Text Field"],
        "2": ["numeric", "Numeric"],
        "3": ["dropdown", "Dropdown List"],
        "4": ["bool", "Boolean"],
        "5": ["multiline", "Multiline"],
        "6": ["date", "Date"],
        # "7": ["checkboxes", "Checkboxes"],
    }

    if id is None or len(id) == 0:
        current_structure_type_json = None
    else:
        # get the structure type from database to work on.
        current_structure_type_json = next(
            config_collection().aggregate(
                [{"$match": {"_id": ObjectId(id)}}, {"$limit": 1}]
            ),
            None,
        )

    # note as the id param is required, all will be posts
    if request.method == "POST":
        # check from which section the button was clicked and which action,
        # will be null if equivilent of GET
        document_id = None
        action = request.form.get("action")
        list_id = request.form.get("list_id")
        if list_id == "zones":
            if action == "add":
                new_zone = request.form.get("new_zone", "").strip()
                if new_zone:
                    current_structure_type_json["zones"].append(new_zone)
            elif action == "remove":
                zone_index = request.form.get("zone_index")
                if zone_index is not None:
                    try:
                        index = int(zone_index)
                        if 0 <= index < len(current_structure_type_json["zones"]):
                            current_structure_type_json["zones"].pop(index)
                    except ValueError:
                        pass
            elif action == "clear":
                current_structure_type_json["zones"].clear()

            # write updated zone information to db
            db_document = config_collection().update_one(
                {"_id": ObjectId(id)},
                {"$set": {"zones": current_structure_type_json["zones"]}},
            )
            document_id = id if db_document.matched_count == 1 else None
        elif list_id == "descriptors":
            # set default document if id none
            if id is None or len(id) == 0:
                current_structure_type_json = default_document()
            current_structure_type_json["descriptor"] = request.form["descriptor"]
            current_structure_type_json["name"] = request.form["name"]
            # write document to database
            if id is None or len(id) == 0:
                db_document = config_collection().insert_one(current_structure_type_json)
                document_id = db_document.inserted_id
            else:
                db_document = config_collection().update_one(
                    {"_id": ObjectId(id)},
                    {
                        "$set": {
                            "descriptor": current_structure_type_json["descriptor"],
                            "name": current_structure_type_json["name"],
                        }
                    },
                )
                document_id = id if db_document.matched_count == 1 else None
        elif list_id == "subtype":
            if action == "add":
                new_subtype_name = request.form.get("new_subtype", "").strip()
                if new_subtype_name:
                    new_subtype = {
                        "name": new_subtype_name,
                        # descriptor: need look up from pear... ### TODO ###
                        "descriptor": "",
                    }
                    current_structure_type_json["sub_types"].append(new_subtype)
            elif action == "remove":
                subtype_index = request.form.get("subtype_index")
                if subtype_index is not None:
                    try:
                        index = int(subtype_index)
                        if 0 <= index < len(current_structure_type_json["sub_types"]):
                            current_structure_type_json["sub_types"].pop(index)
                    except ValueError:
                        pass
            elif action == "clear":
                current_structure_type_json["sub_types"].clear()
            # write updated subtype information to db
            db_document = config_collection().update_one(
                {"_id": ObjectId(id)},
                {"$set": {"sub_types": current_structure_type_json["sub_types"]}},
            )
            document_id = id if db_document.matched_count == 1 else None
        elif list_id == "metadata":
            if action == "add":
                new_metadata_key = request.form.get("metadata_key", "").strip()
                new_metadata_label = request.form.get("metadata_label", "").strip()
                new_metadata_selected_type = request.form.get(
                    "metadata_selected_option"
                )
                is_required = request.form.get("metadata_is_required")
                if is_required:
                    required_status = True
                else:
                    required_status = False
                # get the type name from switch dictionary, coded at top of function.
                metadata_type_name = metadata_type_switch.get(
                    new_metadata_selected_type, "Invalid type?!"
                )[0]
                if new_metadata_key and new_metadata_label:
                    current_structure_type_json["metadata"].append(
                        {
                            "key": new_metadata_key,
                            "label": new_metadata_label,
                            "type": metadata_type_name,
                            "required": required_status,
                            "values": [],
                        }
                    )
            elif action == "remove":
                metadata_index = request.form.get("metadata_index")
                if metadata_index is not None:
                    try:
                        index = int(metadata_index)
                        if 0 <= index < len(current_structure_type_json["metadata"]):
                            current_structure_type_json["metadata"].pop(index)
                    except ValueError:
                        pass
            elif "clear" in request.form:
                current_structure_type_json["metadata"].clear()
            elif action == "remove_dropdown_value":
                metadata_index = request.form.get("metadata_index")
                value_index = request.form.get("bt_value_index")
                if metadata_index is not None:
                    try:
                        metadata_index_int = int(metadata_index)
                        value_index_int = int(value_index)
                        if (
                            0
                            <= metadata_index_int
                            < len(current_structure_type_json["metadata"])
                        ):
                            if (
                                0
                                <= value_index_int
                                < len(
                                    current_structure_type_json["metadata"][
                                        metadata_index_int
                                    ]
                                )
                            ):
                                current_structure_type_json["metadata"][
                                    metadata_index_int
                                ]["values"].pop(value_index_int)
                    except ValueError:
                        pass
            # add metadata dropdown value section
            elif action == "add_dropdown_value":
                metadata_index = request.form.get("metadata_index")
                new_metadata_key = request.form.get("new_dropdown_key", "").strip()
                new_metadata_label = request.form.get("new_dropdown_label", "").strip()
                if metadata_index is not None:
                    try:
                        metadata_index_int = int(metadata_index)
                        if (
                            0
                            <= metadata_index_int
                            < len(current_structure_type_json["metadata"])
                        ):
                            new_value = {
                                "key": new_metadata_key,
                                "label": new_metadata_label,
                            }
                            current_structure_type_json["metadata"][metadata_index_int][
                                "values"
                            ].append(new_value)
                    except ValueError:
                        pass
            elif action == "update":
                new_metadata_label = request.form.get(
                    "metadata_label_update", ""
                ).strip()
                metadata_index = request.form.get("metadata_index_update", "").strip()
                try:
                    metadata_index_int = int(metadata_index)
                    if (
                        0
                        <= metadata_index_int
                        < len(current_structure_type_json["metadata"])
                    ):
                        current_structure_type_json["metadata"][metadata_index_int][
                            "label"
                        ] = new_metadata_label
                        if (
                            current_structure_type_json["metadata"][metadata_index_int][
                                "type"
                            ]
                            == "numeric"
                        ):
                            minValue = request.form.get("minValue", "").strip()
                            maxValue = request.form.get("maxValue", "").strip()
                            unit = request.form.get("unit", "").strip()
                            current_structure_type_json["metadata"][metadata_index_int][
                                "values"
                            ] = [minValue, maxValue, unit]
                        if (
                            current_structure_type_json["metadata"][metadata_index_int][
                                "type"
                            ]
                            == "date"
                        ):
                            date_format = request.form.get("date_format", "").strip()
                            current_structure_type_json["metadata"][metadata_index_int][
                                "values"
                            ] = [date_format]
                        if (
                            current_structure_type_json["metadata"][metadata_index_int][
                                "type"
                            ]
                            == "dropdown"
                        ):
                            for index, value in enumerate(
                                current_structure_type_json["metadata"][
                                    metadata_index_int
                                ]["values"]
                            ):
                                new_value_label = request.form.get(
                                    "dropdown_item_label_" + str(index), ""
                                ).strip()
                                value["label"] = new_value_label
                except ValueError:
                    pass

            # write updated metadata information to db
            db_document = config_collection().update_one(
                {"_id": ObjectId(id)},
                {"$set": {"metadata": current_structure_type_json["metadata"]}},
            )
            document_id = id if db_document.matched_count == 1 else None
        elif list_id == "tabs":
            if action == "add":
                new_tab_name = request.form.get("tab_name", "").strip()
                new_tab_type_selected_option = request.form.get(
                    "tab_type_selected_option"
                )
                new_tab = {
                    "name": new_tab_name,
                    "type": new_tab_type_selected_option,
                    "order": str(len(current_structure_type_json["tabs"]) + 1),
                }
                if new_tab_type_selected_option == "metadata":
                    new_tab["metadata"] = []
                if new_tab_name:
                    current_structure_type_json["tabs"].append(new_tab)
            elif action == "remove":
                tab_index = request.form.get("tab_index")
                if tab_index is not None:
                    try:
                        index = int(tab_index)
                        if 0 <= index < len(current_structure_type_json["tabs"]):
                            current_structure_type_json["tabs"].pop(index)
                    except ValueError:
                        pass
            elif action == "clearAll":
                current_structure_type_json["tabs"].clear()
            elif action == "update":
                new_tab_name = request.form.get("tab_name_update", "").strip()
                tab_index = request.form.get("tabs_index_update", "").strip()
                try:
                    tab_index_int = int(tab_index)
                    if 0 <= tab_index_int < len(current_structure_type_json["tabs"]):
                        current_structure_type_json["tabs"][tab_index_int][
                            "name"
                        ] = new_tab_name
                except ValueError:
                    pass
            # add metadata to tab
            elif action == "add_dropdown_value":
                tabs_index = request.form.get("tabs_index")
                tab_metadata_selected_option = request.form.get(
                    "tab_metadata_selected_option"
                )
                if tabs_index is not None:
                    try:
                        tabs_index_int = int(tabs_index)
                        if (
                            0
                            <= tabs_index_int
                            < len(current_structure_type_json["tabs"])
                        ):
                            current_structure_type_json["tabs"][tabs_index_int][
                                "metadata"
                            ].append(tab_metadata_selected_option)
                    except ValueError:
                        pass
            # remove metadata from tab
            elif action == "remove_dropdown_value":
                tabdata_index = request.form.get("tabdata_index")
                value_index = request.form.get("value_index")
                if tabdata_index is not None:
                    try:
                        tabdata_index_int = int(tabdata_index)
                        value_index_int = int(value_index)
                        if (
                            0
                            <= tabdata_index_int
                            < len(current_structure_type_json["tabs"])
                        ):
                            if (
                                0
                                <= value_index_int
                                < len(
                                    current_structure_type_json["tabs"][
                                        tabdata_index_int
                                    ]
                                )
                            ):
                                current_structure_type_json["tabs"][tabdata_index_int][
                                    "metadata"
                                ].pop(value_index_int)
                    except ValueError:
                        pass
            elif action == "move_up":
                index_str = request.form.get("tab_index")
                try:
                    index = int(index_str)
                    # Swap order attributes
                    (
                        current_structure_type_json["tabs"][index]["order"],
                        current_structure_type_json["tabs"][index - 1]["order"],
                    ) = (
                        current_structure_type_json["tabs"][index - 1]["order"],
                        current_structure_type_json["tabs"][index]["order"],
                    )
                    # Swap positions in list
                    (
                        current_structure_type_json["tabs"][index],
                        current_structure_type_json["tabs"][index - 1],
                    ) = (
                        current_structure_type_json["tabs"][index - 1],
                        current_structure_type_json["tabs"][index],
                    )
                    # should be create in order and stay in order
                    # # Optional: renumber all orders to keep sequential (0,1,2...)
                    # for i, tabs in enumerate(tabs):
                    # tabs['order'] = i
                except ValueError:
                    pass
            elif action == "move_down":
                index_str = request.form.get("tab_index")
                try:
                    index = int(index_str)
                    # Swap order attributes
                    (
                        current_structure_type_json["tabs"][index]["order"],
                        current_structure_type_json["tabs"][index + 1]["order"],
                    ) = (
                        current_structure_type_json["tabs"][index + 1]["order"],
                        current_structure_type_json["tabs"][index]["order"],
                    )
                    # Swap positions in list
                    (
                        current_structure_type_json["tabs"][index],
                        current_structure_type_json["tabs"][index + 1],
                    ) = (
                        current_structure_type_json["tabs"][index + 1],
                        current_structure_type_json["tabs"][index],
                    )
                    # should be create in order and stay in order
                    # # Optional: renumber all orders to keep sequential (0,1,2...)
                    # for i, tabs in enumerate(tabs):
                    # tabs['order'] = i
                except ValueError:
                    pass

            # write updated tab information to db
            db_document = config_collection().update_one(
                {"_id": ObjectId(id)},
                {"$set": {"tabs": current_structure_type_json["tabs"]}},
            )
            document_id = id if db_document.matched_count == 1 else None
        # redirect if document id changed
        if document_id != id:
            return redirect(url_for(f"ims.{structure_type_bp.name}.edit", id=document_id))

    return render_template(
        f"{structure_type_bp.name}/edit.html",
        current_structure_type_json=current_structure_type_json,
        metadata_type_switch=metadata_type_switch,
        id=id,
    )
