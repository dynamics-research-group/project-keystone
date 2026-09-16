from flask import Blueprint, request, redirect, render_template, url_for, abort, current_app, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta


from pbshm.authentication import authenticate_request

from pbshm.ims.db import (
    structure_inspection_collection,
)
from pbshm.ims.structures import (
    _load_structure_or_404,
    _load_structure_type_for,
)

# Create the Pending Inspections Blueprint
pending_inspections_bp = Blueprint(
    "pending_inspections", __name__, url_prefix="/pending_inspections", template_folder="templates"
)

# ---------------------------------------------------------------------------
# widget methods
# ---------------------------------------------------------------------------

@pending_inspections_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["pending_inspections_catalogue"] = _catalogue_pending_inspections

def _catalogue_pending_inspections(structure_id: str = None) -> dict:
    structure = None
    if structure_id is not None:
        structure = _load_structure_or_404(id=structure_id)

    structure_type = _load_structure_type_for(structure) if structure else None

    # for each inspection type in the structure type, get the pending inspections for that type
    data = {}
    inspections_config = structure_type.get("inspections", [])

    for inspection_type in inspections_config.get("types", []) if inspections_config else []:

        lattest_inspection = structure_inspection_collection().aggregate(
            [{"$match": {"asset.name": structure["asset"]["name"], "type": inspection_type["name"]}},
            {
                "$project": {
                    "_id": 1,
                    "date": 1,
                    "type": 1,
                    "comments": 1,
                },
            },
            {"$sort": {"date": -1}},
            {"$limit": 1},
            ]
        )

        # if there is no inspection of this type, then the pending inspection is due now
        if not lattest_inspection:
            data[inspection_type["name"]] = {
                "due_date": "now",
                "days_until_due": 0,
                "type": inspection_type["name"],
            }
        else:
            # get the latest inspection date
            latest_inspection_date = datetime.strptime(next(lattest_inspection, None)["date"], "%Y-%m-%d")

            # calculate the due date based on the inspection type's frequency
            frequency_days = inspection_type.get("period", 0)
            due_date = latest_inspection_date + timedelta(days=frequency_days)

            # calculate days until due
            days_until_due = (due_date - datetime.now()).days

            data[inspection_type["name"]] = {
                "due_date": due_date.strftime("%Y-%m-%d"),
                "days_until_due": days_until_due,
                "type": inspection_type["name"],
            }

    return data