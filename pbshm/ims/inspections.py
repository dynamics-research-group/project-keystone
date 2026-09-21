from bson import ObjectId
from pymongo.command_cursor import CommandCursor
from flask import Blueprint, render_template, request, redirect, url_for, abort

from pbshm.authentication import authenticate_request
from pbshm.db import user_collection

from pbshm.ims.db import (
    config_collection,
    structure_collection,
    inspection_collection,
)

# Create Inspection Blueprint
inspection_bp = Blueprint(
    "inspections", __name__, url_prefix="/inspections", template_folder="templates"
)


# Helper Methods
def _document_or_404(aggregate: CommandCursor) -> dict:
    """Get document form Aggregate command (command cursor) or abort with 404

    Args:
        aggregate (CommandCursor): PyMongo find or aggregate command

    Returns:
        dict: Document from the DB
    """
    document = next(aggregate, None)
    if document is None:
        abort(404)
    document["id"] = document["_id"]
    return document


def _load_inspection(id: str) -> dict:
    """Load inspection report

    Args:
        id (str): inspection report id

    Returns:
        dict: inspection report document
    """
    return _document_or_404(
        inspection_collection().aggregate(
            [{"$match": {"_id": ObjectId(id)}}, {"$limit": 1}]
        )
    )


def _load_structure(id: str = "", name: str = "") -> dict:
    """Load structure

    Args:
        id (str): structure id
        name (str): structure name

    Returns:
        dict: structure document
    """
    if len(id) == len(name) == 0:
        abort(404)
    return _document_or_404(
        structure_collection().aggregate(
            [
                {"$match": {"_id": ObjectId(id)} if len(id) > 0 else {"asset.name": name}},
                {"$limit": 1},
            ]
        )
    )


def _load_structure_type(name: str) -> dict:
    """Load structure type

    Args:
        name (str): structure type name

    Returns:
        dict: structure type document
    """
    return _document_or_404(
        config_collection().aggregate([{"$match": {"name": name}}, {"$limit": 1}])
    )


def _create_inspection(structure_name, inspector, date, type, comments):
    result = inspection_collection().insert_one(
        {
            "asset": {"name": structure_name},
            "inspector": inspector,
            "date": date,
            "type": type,
            "comments": comments,
            "segments": [],
        }
    )
    return result.inserted_id


def _catalogue_data(structure_id: str = None) -> list[dict]:
    structure = None
    if structure_id is not None:
        structure = _load_structure(id=structure_id)

    data = []
    for inspection in inspection_collection().aggregate(
        ([{"$match": {"asset.name": structure["asset"]["name"]}}] if structure else [])
        + [
            {
                "$project": {
                    "_id": 0,
                    "id": "$_id",
                    "asset.name": 1,
                    "date": 1,
                    "inspector": 1,
                    "segment_count": {"$size": "$segments"},
                    "type": 1,
                }
            },
            {"$sort": {"date": -1}},
        ]
    ):
        data.append(inspection)
    return data


# Flask Variables
@inspection_bp.context_processor
def register_theme_variables():
    return dict(section_colour="olive", section_icon="inspections")


# Routes
@inspection_bp.route("/catalogue")
@authenticate_request("ims-inspections-catalogue")
def catalogue():
    return render_template(
        f"{inspection_bp.name}/catalogue.html", data=_catalogue_data()
    )


@inspection_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["inspection_catalogue"] = _catalogue_data


@inspection_bp.route("/<id>")
@authenticate_request("ims-inspections-view")
def view(id):
    inspection = _load_inspection(id)
    structure = _load_structure(name=inspection["asset"]["name"])
    structure_type = _load_structure_type(structure["type"]["name"])
    condition_keys, scale_keys = [], []
    for segment in inspection["segments"]:
        for condition in segment["conditions"]:
            if condition["key"] not in condition_keys:
                condition_keys.append(condition["key"])
        for scale in segment["scales"]:
            if scale["key"] not in scale_keys:
                scale_keys.append(scale["key"])
    return render_template(
        f"{inspection_bp.name}/view.html",
        id=id,
        inspection=inspection,
        structure=structure,
        structure_type=structure_type,
        condition_keys=condition_keys,
        scale_keys=scale_keys,
    )


@inspection_bp.route("/<id>/remove", methods=["POST"])
@authenticate_request("ims-inspections-remove")
def remove(id):
    inspection_collection().delete_one({"_id": ObjectId(id)})
    return redirect(url_for(f"ims.{inspection_bp.name}.catalogue"))


@inspection_bp.route("/edit", defaults={"id": None}, methods=["GET", "POST"])
@inspection_bp.route("/<id>/edit", methods=["GET", "POST"])
@authenticate_request("ims-inspections-edit")
def edit(id):

    # load data
    inspection, structure = {}, {}
    if id is None:
        if not request.args.get("structure_id"):
            return redirect(url_for(f"ims.{inspection_bp.name}.catalogue"))
        structure = _load_structure(id=request.args.get("structure_id"))
    else:
        inspection = _load_inspection(id)
        structure = _load_structure(name=inspection["asset"]["name"])
    structure_type = _load_structure_type(structure["type"]["name"])

    # edit data
    if request.method == "POST":

        # acquire top level inputs
        date = request.form.get("date")
        inspector = request.form.get("inspector")
        type = request.form.get("type")
        comments = request.form.get("comments")

        # set top level
        if id is None:
            id = _create_inspection(
                structure["asset"]["name"], inspector, date, type, comments
            )
            inspection = _load_inspection(id)
        else:
            inspection["date"] = date
            inspection["inspector"] = inspector
            inspection["type"] = type
            inspection["comments"] = comments

        # find comments
        for segment in structure["segments"]:
            # get condition values
            conditions = []
            for condition in structure_type["inspections"]["conditions"]:
                value = request.form.get(
                    f"segment_{segment["key"]}_condition_{condition["key"]}"
                )
                if value and len(value) > 0:
                    try:
                        conditions.append(
                            {"key": condition["key"], "value": int(value)}
                        )
                    except ValueError:
                        continue
            # create or find existing
            comments = request.form.get(f"segment_{segment["key"]}_comments").strip()
            if len(comments) > 0 or len(conditions) > 0:
                # find existing
                existing = False
                for inspection_segment in inspection["segments"]:
                    if inspection_segment["key"] == segment["key"]:
                        existing = True
                        inspection_segment["conditions"] = conditions
                        inspection_segment["comments"] = comments
                        break
                # create new
                if not existing:
                    scales = []
                    for segment_component in structure_type["inspections"][
                        "components"
                    ]:
                        if segment_component["name"].lower() == segment["component"].lower():
                            scales = segment_component["scales"]
                            break
                    inspection["segments"].append(
                        {
                            "key": segment["key"],
                            "scales": scales,
                            "conditions": conditions,
                            "comments": comments,
                        }
                    )

        # update
        inspection_collection().update_one(
            {"_id": ObjectId(id)},
            {
                "$set": {
                    "date": inspection["date"],
                    "inspector": inspection["inspector"],
                    "type": inspection["type"],
                    "comments": inspection["comments"],
                    "segments": inspection["segments"],
                }
            },
        )
        # redirect
        return redirect(url_for(f"ims.{inspection_bp.name}.edit", id=id))

    # lookup inspectors
    user_emails = []
    for user in user_collection().aggregate(
        [{"$project": {"_id": 0, "emailAddress": 1}}, {"$sort": {"emailAddress": 1}}]
    ):
        user_emails.append(user["emailAddress"])

    # render edit template
    return render_template(
        f"{inspection_bp.name}/edit.html",
        id=id,
        inspection=inspection,
        structure=structure,
        structure_type=structure_type,
        lookup_data={
            "inspector": user_emails,
            "type": [type["name"] for type in structure_type["inspections"]["types"]],
        },
    )
