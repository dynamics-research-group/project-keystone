from bson import ObjectId
from pymongo.command_cursor import CommandCursor
from flask import Blueprint, render_template, request, redirect, url_for, abort, jsonify, current_app
from datetime import datetime
import json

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
# Database access, should be moved to db.py (TODO)
# ---------------------------------------------------------------------------

from flask import current_app, g
from pbshm.db import db_connect

# DASHBOARD_COLLECTION needs initialisation

def dashboard_collection():
    """
    Returns the dashboard collection from the database

    Return:
        mongoDB collection: The dashboard collection
    """
    if "dashboard_collection" not in g:
        g.dashboard_collection = db_connect()[current_app.config["DASHBOARD_COLLECTION"]]
    return g.dashboard_collection

# WIDGETS_COLLECTION needs initialisation

def widgets_collection():
    """
    Returns the widgets collection from the database

    Return:
        mongoDB collection: The widgets collection
    """
    if "widgets_collection" not in g:
        g.widgets_collection = db_connect()[current_app.config["WIDGETS_COLLECTION"]]
    return g.widgets_collection

def get_current_user_id():
    """
    Get the current user's ID from the request context.

    Returns:
        str: The current user's ID.
    """
    # Assuming you have a way to get the current user ID, e.g., from session or token
    # Replace this with your actual implementation
    return "current_user_id"  # Placeholder, replace with actual logic to get user ID

# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------


def get_dashboard(user_id, name="default"):
    return dashboard_collection().find_one(
        {"user_id": user_id, "name": name}
    )

def save_widget_order(user_id, ordered_ids, name="default"):
    dashboard_collection().update_one(
        {"user_id": user_id, "name": name},
        {
            "$set": {
                "widget_ids": ordered_ids,
                "updated_at": datetime.utcnow(),
            }
        },
        upsert=True,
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

    user_id = get_current_user_id()

    saved = dashboard_collection().find_one({"user_id": user_id})
    ordered_ids = saved["widget_ids"] if saved else []

    # One query, keyed by the widget's own "id" field
    all_widgets = {doc["id"]: doc for doc in widgets_collection().find()}

    # Saved widgets first, in the user's order...
    widgets = [
        all_widgets[wid]
        for wid in ordered_ids
        if wid in all_widgets
    ]

    # ...then any widgets the user hasn't seen yet, appended at the end
    seen = set(ordered_ids)
    widgets += [
        doc for wid, doc in all_widgets.items()
        if wid not in seen
    ]

    return render_template(
        f"{dashboard_bp.name}/dashboard.html",
        widgets=widgets,
    )

@dashboard_bp.route("/save-widget-order", methods=["POST"])
def save_widget_order_route():
    data = request.get_json() or {}
    order = data.get("order", [])
    user_id = get_current_user_id()

    if not isinstance(order, list) or not all(isinstance(x, str) for x in order):
        return jsonify({"error": "Invalid order"}), 400

    if len(order) != len(set(order)):
        return jsonify({"error": "Duplicate widget IDs"}), 400

    # Validate against the widget "id" field, not "_id"
    known = set(widgets_collection().distinct("id", {"id": {"$in": order}}))
    if known != set(order):
        return jsonify({"error": "Unknown widget ID"}), 400

    dashboard_collection().update_one(
        {"user_id": user_id},
        {
            "$set": {
                "widget_ids": order,
                "updated_at": datetime.utcnow(),
            }
        },
        upsert=True,
    )
    return jsonify({"status": "success"})