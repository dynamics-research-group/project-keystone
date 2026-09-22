from bson import ObjectId
from pymongo.command_cursor import CommandCursor
from flask import Blueprint, render_template, request, redirect, url_for, abort

from pbshm.authentication import authenticate_request

#from pbshm.ims.db import (
#    config_collection,
#    structure_asset_collection,
#    structure_inspection_collection,
#)

# Create dashboard Blueprint
dashboard_bp = Blueprint(
    "dashboard", __name__, url_prefix="/dashboard", template_folder="templates"
)

# ---------------------------------------------------------------------------
# widget methods
# ---------------------------------------------------------------------------

#@files_bp.record_once
#def register_functions(state):
#    state.app.jinja_env.globals["files_catalogue"] = _catalogue_data

# ---------------------------------------------------------------------------
# Dashboard Routes
# ---------------------------------------------------------------------------


@dashboard_bp.route("/", methods=["GET"])
@authenticate_request("ims-dashboard")
def dashboard():
    """Render the dashboard page."""

    widgets = [
        {
            "name": "Pending Inspections in the next 30 days",
            "template": "dashboard/widgets/pendinginspections.html",
            "id": "pending_inspections",
        },
        {
            "name": "Statistics",
            "template": "dashboard/widgets/statistics.html",
            "id": "statistics",
        },
    ]


    return render_template(
        f"{dashboard_bp.name}/dashboard.html",
        widgets=widgets,
    )