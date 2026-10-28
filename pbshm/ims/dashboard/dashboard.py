from bson import ObjectId
from pymongo.command_cursor import CommandCursor
from flask import Blueprint, flash, render_template, request, redirect, url_for, abort, jsonify, current_app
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


NUM_COLUMNS = 2


@dashboard_bp.route("/", methods=["GET"])
@authenticate_request("ims-dashboard")
def dashboard():
    """Render the dashboard page."""
    user_id = get_current_user_id()

    saved = dashboard_collection().find_one({"user_id": user_id}) or {}
    enabled = saved.get("enabled_widget_ids", [])

    # Only widgets the user has switched on
    all_widgets = {
        doc["id"]: doc
        for doc in widgets_collection().find({"id": {"$in": enabled}})
    }

    saved_columns = saved.get("columns")
    if saved_columns is None:
        # Fallback for the old flat order: deal widgets out across columns
        flat = saved.get("widget_ids", [])
        saved_columns = [flat[i::NUM_COLUMNS] for i in range(NUM_COLUMNS)]

    # Build columns in the saved order, skipping widgets that are
    # disabled, deleted or duplicated
    seen = set()
    columns = []
    for col_ids in saved_columns[:NUM_COLUMNS]:
        col = []
        for wid in col_ids:
            if wid in all_widgets and wid not in seen:
                col.append(all_widgets[wid])
                seen.add(wid)
        columns.append(col)

    while len(columns) < NUM_COLUMNS:
        columns.append([])

    # Enabled widgets that haven't been placed yet go in the shortest column
    for wid, doc in all_widgets.items():
        if wid not in seen:
            min(columns, key=len).append(doc)

    return render_template(
        f"{dashboard_bp.name}/dashboard.html",
        columns=columns,
        has_widgets=bool(all_widgets),
    )


@dashboard_bp.route("/save-widget-order", methods=["POST"])
@authenticate_request("ims-dashboard")
def save_widget_order_route():
    data = request.get_json() or {}
    columns = data.get("columns")
    user_id = get_current_user_id()

    if (
        not isinstance(columns, list)
        or len(columns) != NUM_COLUMNS
        or not all(
            isinstance(col, list) and all(isinstance(x, str) for x in col)
            for col in columns
        )
    ):
        return jsonify({"error": "Invalid layout"}), 400

    flat = [wid for col in columns for wid in col]

    if len(flat) != len(set(flat)):
        return jsonify({"error": "Duplicate widget IDs"}), 400

    known = set(widgets_collection().distinct("id", {"id": {"$in": flat}}))
    if known != set(flat):
        return jsonify({"error": "Unknown widget ID"}), 400

    dashboard_collection().update_one(
        {"user_id": user_id},
        {
            "$set": {
                "columns": columns,
                "updated_at": datetime.utcnow(),
            }
        },
        upsert=True,
    )
    return jsonify({"status": "success"})

@dashboard_bp.route("/configure", methods=["GET", "POST"])
@authenticate_request("ims-dashboard-configure")
def configure():
    user_id = get_current_user_id()

    if request.method == "POST":
        submitted = set(request.form.getlist("active_widgets"))
        all_ids = set(widgets_collection().distinct("id"))

        if not submitted <= all_ids:
            abort(400, "Unknown widget ID")

        dashboard_collection().update_one(
            {"user_id": user_id},
            {
                "$set": {
                    "enabled_widget_ids": sorted(submitted),
                    "updated_at": datetime.utcnow(),
                }
            },
            upsert=True,
        )
        flash("Dashboard updated", "success")
        return redirect(url_for("dashboard.dashboard.dashboard"))

    saved = dashboard_collection().find_one({"user_id": user_id}) or {}
    enabled = set(saved.get("enabled_widget_ids", []))
    widgets = list(widgets_collection().find().sort("title", 1))

    return render_template(
        f"{dashboard_bp.name}/config.html",
        widgets=widgets,
        enabled=enabled,
    )