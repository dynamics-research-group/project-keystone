from flask import (
    Blueprint,
    request,
    redirect,
    render_template,
    url_for,
    abort,
    current_app,
    jsonify,
    send_from_directory,
)
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta


from pbshm.authentication import authenticate_request

from pbshm.ims.db import (
    structure_inspection_collection,
    config_collection,
    structure_asset_collection,
)
from pbshm.ims.structures import (
    _load_structure_or_404,
    _load_structure_type_for,
)

# Create the Pending Inspections Blueprint
pending_inspections_bp = Blueprint(
    "pending_inspections",
    __name__,
    url_prefix="/pending_inspections",
    template_folder="templates",
)


# ---------------------------------------------------------------------------
# helper functions
# ---------------------------------------------------------------------------
def _get_all_structure_types_inspections() -> dict:
    """Get all structure types from the config collection."""
    structure_types = []
    for doc in config_collection().aggregate([
        {
            "$project": {
                "name": 1,
                "inspections": 1,
            }
        },
    ]) : structure_types.append(doc)
    return structure_types

def _get_all_structure_names_for_structure_type(structure_type: dict) -> list:
    """Get all structure names for a given structure type."""

    structures = list(structure_asset_collection().aggregate([
        {
            "$match": {
                "type.name": structure_type["name"],
            }
        },
        {
            "$project": {
                "_id": 1,
                "asset.name": 1,
            }
        },
    ]))
    return structures

# ---------------------------------------------------------------------------
# widget methods
# ---------------------------------------------------------------------------


@pending_inspections_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["pending_inspections_catalogue"] = (
        _catalogue_pending_inspections
    )


def _catalogue_pending_inspections(structure_id: str = None) -> dict:
    structure = None
    if structure_id is not None:
        structure = _load_structure_or_404(id=structure_id)

    structure_types = (
        [_load_structure_type_for(structure)]
        if structure
        else _get_all_structure_types_inspections()
    )

    data = {}
    # for all structure types, get the pending inspections for each type
    for structure_type in structure_types:

        inspections_config = structure_type["inspections"]

        # for each inspection type in the structure type, get the pending inspections for that type
        for inspection_type in (
            inspections_config["types"] if inspections_config else []
        ):

            # for all structures in structure type, and inspection type
            for current_structure in _get_all_structure_names_for_structure_type(structure_type):

                current_structure_name = current_structure["asset"]["name"]
                current_inspection_type_name = inspection_type["name"].lower()

                lattest_inspection = next(structure_inspection_collection().aggregate(
                    [
                        {
                            "$match": {
                                "asset.name": current_structure_name,
                                "type": current_inspection_type_name,
                            }
                        },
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
                ), None)

                if current_structure_name not in data:
                    data[current_structure_name] = []

                # if there is no inspection of this type, then the pending inspection is due now
                if not lattest_inspection:
                    data[current_structure_name].append({
                        "due_date": "now",
                        "days_until_due": 0,
                        "type": inspection_type["name"],
                    })
                else:
                    # get the latest inspection date
                    latest_inspection_date = datetime.strptime(
                        lattest_inspection["date"], "%Y-%m-%d"
                    )

                    # calculate the due date based on the inspection type's frequency
                    frequency_days = inspection_type.get("period", 0)
                    due_date = latest_inspection_date + timedelta(days=frequency_days)

                    # calculate days until due
                    days_until_due = (due_date - datetime.now()).days

                    data[current_structure_name].append({
                        "due_date": due_date.strftime("%Y-%m-%d"),
                        "days_until_due": days_until_due,
                        "type": inspection_type["name"],
                    })

    return data
