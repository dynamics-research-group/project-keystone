from importlib import metadata
import re
from bson import ObjectId
from flask import Blueprint, request, redirect, render_template, url_for, abort
from dateutil.parser import parse as parse_date

from pbshm.authentication import authenticate_request

from pbshm.ims.db import (
    config_collection,
    structure_asset_collection,
)

from pbshm.ims.structures import (
    _load_structure_type_or_404,
    _load_structure_or_404,
    structure_bp,
)

# Create the IMS Blueprint
search_bp = Blueprint(
    "search", __name__, url_prefix="/search", template_folder="templates"
)

# ---------------------------------------------------------------------------
# widget methods
# ---------------------------------------------------------------------------

@search_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["selectable_fields"] = _searchable_fields
    state.app.jinja_env.globals["search_dict"] = _structure_type_lookup_data

def _searchable_fields(structure_type_id: str = None) -> dict:
    """Returns a list of searchable fields for the given structure type."""
    structure_type = (
        _load_structure_type_or_404(structure_type_id) if structure_type_id else None
    )
    metadata_list = _get_metadata_list(structure_type)
    selectable_fields = {"metadata": metadata_list}
    selectable_fields["asset"] = [
        {"key": "owner", "label": "Owner", "type": "field"},
        {"key": "manager", "label": "Manager", "type": "field"},
    ]
    selectable_fields["segments"] = [
        {"key": "segment_name", "label": "Segment Name", "type": "field"},
        {"key": "element", "label": "Element", "type": "field"},
    ]
    return selectable_fields

def _structure_type_lookup_data(structure_type_id: str = None) -> dict:
    """Returns a list of (key, values) tuples for the given structure type's lookup data."""
    structure_type = (
        _load_structure_type_or_404(structure_type_id) if structure_type_id else None
    )
    if structure_type is None:
        # look through all structure types to get the union of all zones and subtypes, only used for search
        structure_types = config_collection().find({"type": "structure"})
        structure_types_list = [struct_type["name"] for struct_type in structure_types]
        sub_types = [
            sub_type["name"] for sub_type in structure_types.distinct("sub_types")
        ]
        zones = [zone for zone in structure_types.distinct("zones")]
        return [
            ("structure_type", structure_types_list),
            ("subtype", sub_types),
            ("zone", zones),
            ("status", ["active", "legacy"]),
        ]
    else:
        return [
            ("zone", structure_type["zones"]),
            ("subtype", [sub_type["name"] for sub_type in structure_type["sub_types"]]),
            ("status", ["active", "legacy"]),
        ]


# ---------------------------------------------------------------------------
# Catalogue search Helper functions
# ---------------------------------------------------------------------------


def _make_mongodb_regex(request, query_name, search_name, search_conditions, data_type):
    if data_type == "numeric":
        if (
            query_name + "_min" not in request.args
            and query_name + "_max" not in request.args
        ):
            return
        query_min = request.args.get(query_name + "_min", "").strip()
        query_max = request.args.get(query_name + "_max", "").strip()
        query_min_esc = re.escape(query_min)
        query_max_esc = re.escape(query_max)
        search_dict = {}
        try:
            if query_min == "" and query_max == "":
                return
            else:
                if query_min != "" and query_max != "":
                    search_dict["$gte"] = float(query_min_esc)
                    search_dict["$lte"] = float(query_max_esc)
                else:
                    if query_max == "":
                        search_dict["$gte"] = float(query_min_esc)
                    if query_min == "":
                        search_dict["$lte"] = float(query_max_esc)
            search_conditions.append({search_name: search_dict})
        except ValueError:
            return
    elif data_type == "date":
        if (
            query_name + "_min" not in request.args
            and query_name + "_max" not in request.args
        ):
            return
        query_min = request.args.get(query_name + "_min", "").strip()
        query_max = request.args.get(query_name + "_max", "").strip()
        search_dict = {}
        try:
            if query_min == "" and query_max == "":
                return
            else:
                if query_min != "" and query_max != "":
                    search_dict["$gte"] = parse_date(query_min)
                    search_dict["$lte"] = parse_date(query_max)
                else:
                    if query_max == "":
                        search_dict["$gte"] = parse_date(query_min)
                    if query_min == "":
                        search_dict["$lte"] = parse_date(query_max)
            search_conditions.append({search_name: search_dict})
        except ValueError:
            return
    else:
        query = request.args.get(query_name, "").strip()
        operator = request.args.get("operator_" + query_name, "").strip()
        if query != "":
            escaped = re.escape(query)
            if operator == "contains":
                pattern = f".*{escaped}.*"
            elif operator == "starts_with":
                pattern = f"^{escaped}"
            elif operator == "ends_with":
                pattern = f"{escaped}$"
            elif operator == "matches":
                pattern = f"^{escaped}$"
            else:
                # default to matches
                pattern = f"^{escaped}$"
            if data_type == "dropdown" or data_type == "bool":

                search_conditions.append(
                    {search_name: {"$regex": pattern, "$options": "i"}}
                )
            elif data_type == "string" or data_type == "field":
                search_conditions.append(
                    {search_name: {"$regex": pattern, "$options": "i"}}
                )
            else:
                search_conditions.append(
                    {search_name: {"$regex": pattern, "$options": "i"}}
                )

def to_mongo_format(py_format):
    """Convert a Java/SimpleDateFormat style format to MongoDB strftime."""
    mapping = {
        "yyyy": "%Y",
        "yy": "%y",
        "MM": "%m",
        "dd": "%d",
        "HH": "%H",
        "mm": "%M",
        "ss": "%S",
        # Add more if needed
    }
    # Replace tokens in order (longest first to avoid partial replacements)
    for token, spec in sorted(mapping.items(), key=lambda x: -len(x[0])):
        py_format = py_format.replace(token, spec)
    return py_format

def _get_metadata_list(structure_type):
    """Returns a list of metadata fields for the given structure type."""
    if structure_type is None:

        pipeline = [
            {"$match": {"type": "structure"}},
            {"$unwind": "$metadata"},
            {
                "$group": {
                    "_id": {
                        "key": "$metadata.key",
                        "label": "$metadata.label",
                        "type": "$metadata.type",
                        "values": "$metadata.values",
                    }
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "key": "$_id.key",
                    "label": "$_id.label",
                    "type": "$_id.type",
                    "values": "$_id.values",
                }
            },
            {"$sort": {"label": 1}},
        ]
        return list(config_collection().aggregate(pipeline))
    else:
        return structure_type["metadata"]

# ---------------------------------------------------------------------------
# Catalogue, structure add/remove, view & edit (overview)
# ---------------------------------------------------------------------------

@search_bp.route("/<structure_type_id>/search")
@search_bp.route("/search")
@authenticate_request("ims-structures-catalog")
def search(structure_type_id=None):
    """Returns a searched catalogue/list page for structures, optionally scoped to a structure type."""
    structure_type = (
        _load_structure_type_or_404(structure_type_id) if structure_type_id else None
    )
    match_dict = {"type.name": structure_type["name"]} if structure_type else {}
    search_params = {}  # to pass variable to the frontend
    search_conditions = []
    search_params = request.args.to_dict()
    metadata_list = _get_metadata_list(structure_type)

    
    name_to_db_field = [
        ("tag", "asset.tag", "string"),
        ("name", "asset.name", "string"),
        ("owner", "asset.owner", "string"),
        ("manager", "asset.manager", "string"),
        ("zone", "asset.zone", "string"),
        ("subtype", "type.type.name", "string"),
        ("segment_name", "segments.name", "string"),
        ("element", "segments.elements", "string"),
        # ('status', 'asset.status', 'string'), # still needs implementation , not fully present in data
    ]
    # Build temporary aggregation pipeline to parse the date strings into datetime objects for comparison
    convert_date_Fields_pipeline = {}
    projection_stage = {
        "_id": 0,
        "id": "$_id",
        "name": 1,
        "type.name": 1,
        "type.type.name": 1,
        "asset": 1,
        "segments_count": {"$size": "$segments"},
        "status": 1,
    }

    for metadata in metadata_list:
        name_to_db_field.append(
            (f'{metadata["key"]}', f'metadata.{metadata["key"]}', metadata["type"])
        )
        if metadata["type"] == "date":
            try:
                format_string = to_mongo_format(metadata["values"][0])
                if format_string == "%Y":
                    format_string = "%Y-%m-%d"

                    convert_date_Fields_pipeline[
                        f'metadata.{metadata["key"]}' + "converted"
                    ] = {
                        "$dateFromString": {
                            "dateString": {
                                "$concat": ["$metadata.YearBuilt", "-01-01"]
                            },
                            "format": format_string,
                            "onError": None,
                            "onNull": None,
                        }
                    }

                else:
                    convert_date_Fields_pipeline[
                        f'metadata.{metadata["key"]}' + "converted"
                    ] = {
                        "$dateFromString": {
                            "dateString": f'metadata.{metadata["key"]}',
                            "format": format_string,
                            "onError": None,
                            "onNull": None,
                        }
                    }
            except IndexError:
                convert_date_Fields_pipeline[
                    f'metadata.{metadata["key"]}' + "converted"
                ] = {
                    "$dateFromString": {
                        "dateString": f'metadata.{metadata["key"]}',
                        "format": format_string,
                        "onError": None,
                        "onNull": None,
                    }
                }

    for query_name, search_name, data_type in name_to_db_field:

        if data_type == "date":
            _make_mongodb_regex(
                request,
                query_name,
                search_name + "converted",
                search_conditions,
                data_type,
            )
        else:
            _make_mongodb_regex(
                request, query_name, search_name, search_conditions, data_type
            )

    # search structure types if needed, and add types to structure search conditions
    structure_type_tabs = request.args.get("structure_type_tabs", "").strip()
    if structure_type_tabs != "":
        # check operator for structure_type_tabs, default to contains
        operator = request.args.get("operator_structure_type_tabs", "contains").strip()
        structure_type_tabs_regex = re.escape(structure_type_tabs)
        if operator == "contains":
            structure_type_tabs_regex = f".*{structure_type_tabs_regex}.*"
        elif operator == "starts_with":
            structure_type_tabs_regex = f"^{structure_type_tabs_regex}"
        elif operator == "ends_with":
            structure_type_tabs_regex = f"{structure_type_tabs_regex}$"
        elif operator == "matches":
            structure_type_tabs_regex = f"^{structure_type_tabs_regex}$"
        else:
            # default to matches
            structure_type_tabs_regex = f"^{structure_type_tabs_regex}$"
        pipeline = [
            {
                "$match": {
                    "type": "structure",
                    "tabs.name": {"$regex": structure_type_tabs_regex, "$options": "i"},
                }
            },
            {"$project": {"_id": 0, "name": 1}},
        ]
        structure_type_list = list(config_collection().aggregate(pipeline))
        structure_type_names = [
            structure_type["name"] for structure_type in structure_type_list
        ]

        if len(structure_type_names) > 0:
            search_conditions.append({"type.name": {"$in": structure_type_names}})

    if len(search_conditions) > 0:
        match_dict["$and"] = search_conditions

    data = []
    for structure in structure_asset_collection().aggregate(
        [
            {"$addFields": convert_date_Fields_pipeline},
            {"$match": match_dict},
            {"$project": projection_stage},
            {"$sort": {"name": 1}},
        ]
    ):
        data.append(structure)

    available_structure_types = None
    if structure_type is None:
        available_structure_types = list(
            config_collection().aggregate(
                [
                    {"$match": {"type": "structure"}},
                    {"$project": {"_id": 0, "id": "$_id", "name": 1}},
                    {"$sort": {"name": 1}},
                ]
            )
        )

    lookup_data = _structure_type_lookup_data(structure_type)

    return render_template(
        f"{structure_bp.name}/catalogue.html",
        data=data,
        structure_type=structure_type,
        struct_type_id=structure_type_id,
        available_structure_types=available_structure_types,
        lookup_data=lookup_data,
        search_params=search_params,
    )


