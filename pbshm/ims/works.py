from bson import ObjectId
from pymongo.command_cursor import CommandCursor
from flask import Blueprint, render_template, request, redirect, url_for, abort

from pbshm.authentication import authenticate_request
from pbshm.db import user_collection

from pbshm.ims.db import (
    config_collection,
    structure_collection,
    inspection_collection,
    work_collection,
)

# Create Work Blueprint
work_bp = Blueprint("works", __name__, url_prefix="/works", template_folder="templates")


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


def _load_work(id: str) -> dict:
    """Load work order

    Args:
        id (str): work order id

    Returns:
        dict: work order document
    """
    return _document_or_404(
        work_collection().aggregate([{"$match": {"_id": ObjectId(id)}}, {"$limit": 1}])
    )


def _load_inspection(name: str, date: str = "") -> dict:
    """Load inspection report

    Args:
        id (str): inspection report id

    Returns:
        dict: inspection report document
    """
    if len(name) == 0:
        abort(404)
    return _document_or_404(
        inspection_collection().aggregate(
            [
                {
                    "$match": {"asset.name": name}
                    | ({"date": date} if len(date) > 0 else {})
                },
                {
                    "$addFields": {
                        "date_year": {
                            "$toInt": {"$arrayElemAt": [{"$split": ["$date", "-"]}, 0]}
                        },
                        "date_month": {
                            "$toInt": {"$arrayElemAt": [{"$split": ["$date", "-"]}, 1]}
                        },
                        "date_day": {
                            "$toInt": {"$arrayElemAt": [{"$split": ["$date", "-"]}, 2]}
                        },
                    }
                },
                {"$sort": {"date_year": -1, "date_month": -1, "date_day": -1}},
                {"$project": {"date_year": 0, "date_month": 0, "date_day": 0}},
                {"$limit": 1},
            ]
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
                {
                    "$match": (
                        {"_id": ObjectId(id)} if len(id) > 0 else {"asset.name": name}
                    )
                },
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


def _create_work(structure_name, inspection_date, planner, date, status, comments):
    result = work_collection().insert_one(
        {
            "asset": {"name": structure_name},
            "inspection": {"date": inspection_date},
            "planner": planner,
            "date": date,
            "status": status,
            "comments": comments,
            "contractor": {},
            "stages": {"estimated": {}, "quoted": {}, "completed": {}},
            "segments": [],
        }
    )
    return result.inserted_id


def _catalogue_data(structure_id: str = None) -> list[dict]:
    structure = None
    if structure_id is not None:
        structure = _load_structure(id=structure_id)

    data = []
    for work in work_collection().aggregate(
        ([{"$match": {"asset.name": structure["asset"]["name"]}}] if structure else [])
        + [
            {
                "$project": {
                    "_id": 0,
                    "id": "$_id",
                    "asset.name": 1,
                    "inspection.date": 1,
                    "date": 1,
                    "planner": 1,
                    "segment_count": {"$size": "$segments"},
                    "current_cost": {
                        "$cond": [
                            {"$gt": ["$stages.completed.cost", 0]},
                            "$stages.completed.cost",
                            {
                                "$cond": [
                                    {"$gt": ["$stages.quoted.cost", 0]},
                                    "$stages.quoted.cost",
                                    "$stages.estimated.cost",
                                ]
                            },
                        ]
                    },
                    "status": 1,
                }
            }
        ]
    ):
        data.append(work)
    return data


# Flask Variables
@work_bp.context_processor
def register_theme_variables():
    return dict(section_colour="plum", section_icon="works")


# Routes
@work_bp.route("/catalogue")
@authenticate_request("ims-works-catalogue")
def catalogue():
    return render_template(f"{work_bp.name}/catalogue.html", data=_catalogue_data())


@work_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["work_catalogue"] = _catalogue_data


@work_bp.route("/<id>")
@authenticate_request("ims-works-view")
def view(id):
    work = _load_work(id)
    structure = _load_structure(name=work["asset"]["name"])
    inspection = _load_inspection(
        name=work["asset"]["name"], date=work["inspection"]["date"]
    )
    structure_type = _load_structure_type(structure["type"]["name"])
    return render_template(
        f"{work_bp.name}/view.html",
        id=id,
        work=work,
        structure=structure,
        inspection=inspection,
        structure_type=structure_type,
    )


@work_bp.route("/<id>/remove", methods=["POST"])
@authenticate_request("ims-works-remove")
def remove(id):
    work_collection().delete_one({"_id": ObjectId(id)})
    return redirect(url_for(f"ims.{work_bp.name}.catalogue"))


@work_bp.route("/edit", defaults={"id": None}, methods=["GET", "POST"])
@work_bp.route("/<id>/edit", methods=["GET", "POST"])
@authenticate_request("ims-works-edit")
def edit(id):

    # load data
    work, structure, inspection = {}, {}, {}
    if id is None:
        if not request.args.get("structure_id"):
            return redirect(url_for(f"ims.{work_bp.name}.catalogue"))
        structure = _load_structure(id=request.args.get("structure_id"))
        inspection = _load_inspection(name=structure["asset"]["name"])
    else:
        work = _load_work(id)
        structure = _load_structure(name=work["asset"]["name"])
        inspection = _load_inspection(
            name=work["asset"]["name"], date=work["inspection"]["date"]
        )
    structure_type = _load_structure_type(structure["type"]["name"])

    # postback
    if request.method == "POST":

        # acquire top level inputs
        date = request.form.get("date")
        planner = request.form.get("planner")
        status = request.form.get("status")
        comments = request.form.get("comments")

        # set top level
        if id is None:
            id = _create_work(
                structure["asset"]["name"],
                inspection["date"],
                planner,
                date,
                status,
                comments,
            )
            work = _load_work(id)
        else:
            work["date"] = date
            work["planner"] = planner
            work["status"] = status
            work["comments"] = comments

        # contractors
        for key in ["name", "contact"]:
            field = request.form.get(f"contractor_{key}")
            work["contractor"][key] = field

        # stages
        for key in ["estimated", "quoted", "completed"]:
            stage_date = request.form.get(f"stage_{key}_date")
            stage_cost = request.form.get(f"stage_{key}_cost")
            stage_handler = request.form.get(f"stage_{key}_handler")
            work["stages"][key]["date"] = stage_date
            work["stages"][key]["cost"] = round(float(stage_cost), 2)
            work["stages"][key]["handler"] = stage_handler

        # segments
        for segment in structure["segments"]:
            # check for existing
            existing_index = -1
            for index in range(0, len(work["segments"])):
                if work["segments"][index]["key"] == segment["key"]:
                    existing_index = index
                    break

            # get condition values
            conditions = []
            for condition in structure_type["inspections"]["conditions"]:
                value = request.form.get(
                    f"segment_{segment["key"]}_condition_{condition["key"]}"
                )
                if value and len(value) > 0:
                    try:
                        value_int = int(value)
                        if (value_int) >= 0:
                            conditions.append(
                                {"key": condition["key"], "value": value_int}
                            )
                    except ValueError:
                        continue
            comments = request.form.get(f"segment_{segment["key"]}_comments").strip()
            # create, update or remove
            if len(comments) == 0 and len(conditions) == 0 and existing_index >= 0:
                work["segments"].pop(existing_index)
            elif len(comments) > 0 or len(conditions) > 0:
                if existing_index >= 0:
                    # update existing entry
                    work["segments"][existing_index]["proposed"][
                        "conditions"
                    ] = conditions
                    work["segments"][existing_index]["proposed"]["comments"] = comments
                else:
                    # create new entry
                    ref_scales, ref_conditions, ref_comments = [], [], ""
                    for inspection_segment in inspection["segments"]:
                        if inspection_segment["key"] == segment["key"]:
                            ref_scales = inspection_segment["scales"]
                            ref_conditions = inspection_segment["conditions"]
                            ref_comments = inspection_segment["comments"]
                    work["segments"].append(
                        {
                            "key": segment["key"],
                            "assessed": {
                                "scales": ref_scales,
                                "conditions": ref_conditions,
                                "comments": ref_comments,
                            },
                            "proposed": {
                                "conditions": conditions,
                                "comments": comments,
                            },
                        }
                    )
        # update
        work_collection().update_one(
            {"_id": ObjectId(id)},
            {
                "$set": {
                    "date": work["date"],
                    "planner": work["planner"],
                    "status": work["status"],
                    "comments": work["comments"],
                    "contractor": work["contractor"],
                    "stages": work["stages"],
                    "segments": work["segments"],
                }
            },
        )
        # redirect
        return redirect(url_for(f"ims.{work_bp.name}.edit", id=id))

    # lookup planners
    user_emails = []
    for user in user_collection().aggregate(
        [{"$project": {"_id": 0, "emailAddress": 1}}, {"$sort": {"emailAddress": 1}}]
    ):
        user_emails.append(user["emailAddress"])

    # render edit tempalte
    return render_template(
        f"{work_bp.name}/edit.html",
        id=id,
        work=work,
        structure=structure,
        inspection=inspection,
        structure_type=structure_type,
        lookup_data={
            "planner": user_emails,
            "status": [
                status["name"] for status in structure_type["works"]["statuses"]
            ],
        },
    )
