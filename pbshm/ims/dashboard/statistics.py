from bson import ObjectId
from pymongo.command_cursor import CommandCursor
from flask import Blueprint, render_template, request, redirect, url_for, abort

from pbshm.authentication import authenticate_request

from pbshm.ims.db import (
    config_collection,
    structure_asset_collection,
    structure_inspection_collection,
)

from pbshm.ims.dashboard.pending_inspections import _catalogue_pending_inspections

# Create statistics Blueprint
statistics_bp = Blueprint(
    "statistics", __name__, url_prefix="/statistics", template_folder="templates"
)

# ---------------------------------------------------------------------------
# Helper methods
# ---------------------------------------------------------------------------

def _structure_count():
    """Return the count of structures."""
    count = structure_asset_collection().count_documents({})
    return count

def _inspections_due_30days_count():
    """Return the count of inspections due in the next 30 days."""
    pending_inspections = _catalogue_pending_inspections()
    count = 0
    for structure in pending_inspections.keys():
        for inspection in pending_inspections[structure]:
            if inspection["days_until_due"] <= 30:
                count += 1
    return count

    
# ---------------------------------------------------------------------------
# widget methods
# ---------------------------------------------------------------------------

@statistics_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["structure_count"] = _structure_count
    state.app.jinja_env.globals["inspections_due_30days_count"] = _inspections_due_30days_count

# ---------------------------------------------------------------------------
# Statistics Routes
# ---------------------------------------------------------------------------