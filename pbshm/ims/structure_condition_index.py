from bson import ObjectId
from pymongo.command_cursor import CommandCursor
from flask import Blueprint, render_template, request, redirect, url_for, abort
from urllib.request import urlopen
import json


from pbshm.authentication import authenticate_request


from pbshm.ims.db import (
    structure_asset_collection,
)

from pbshm.ims.dashboard import (
    dashboard_bp,
)

# Create Inspection Blueprint
structure_condition_index_bp = Blueprint(
    "structure_condition_index",
    __name__,
    url_prefix="/structure_condition_index",
    template_folder="templates",
)

# ---------------------------------------------------------------------------
# Widget functions
# --------------------------------------------------------------------------

@structure_condition_index_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["structure_condition_index"] = _structure_condition_index


def _structure_condition_index() -> dict:
    """
    Gets the Structure Condition Index (SCI) assessment data.
    """
    return {}

def _assess():
    """
    Performs the Structure Condition Index (SCI) assessment.
    """
    # Placeholder for assessment logic
    pass

# ---------------------------------------------------------------------------
# Structure Condition Index (SCI) Assessment
# --------------------------------------------------------------------------


@structure_condition_index_bp.route("/assess", defaults={"id": None}, methods=["GET"])
@structure_condition_index_bp.route("/<id>/assess", methods=["GET"])
@authenticate_request("ims-structure_condition_index-assess")
def assess(id):

    _assess()

    # redirect to the structures catalogue page after assessment
    return redirect(url_for(f"ims.{dashboard_bp.name}"))