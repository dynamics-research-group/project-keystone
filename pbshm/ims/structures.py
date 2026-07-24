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

# Create the IMS Blueprint
structure_bp = Blueprint(
    "structures", __name__, url_prefix="/structures", template_folder="templates"
)


# ---------------------------------------------------------------------------
# Helpers shared across every sub-resource (segments, elements, metadata)
# ---------------------------------------------------------------------------

def _create_structure(structure_type_name, tag, name, owner, manager, zone, subtype, enabled, ):
    result = structure_asset_collection().insert_one(
        {
            "asset": {"tag": tag, "name": name, "owner": owner, "manager": manager, "zone": zone},
            "type": {"name": structure_type_name, "type": {"name": subtype}},
            "metadata": {},
            "segments": [],
            "status": enabled,
        }
    )
    return result.inserted_id


def _load_structure_type_or_404(structure_type_id):
    """Loads a full structure type document by id, aborting with 404 if it doesn't exist."""
    structure_type = next(
        config_collection().aggregate(
            [{"$match": {"_id": ObjectId(structure_type_id)}}, {"$limit": 1}]
        ),
        None,
    )
    if structure_type is None:
        abort(404)
    structure_type["id"] = structure_type["_id"]
    return structure_type


def _load_structure_or_404(id):
    """Loads a structure document by id, aborting with 404 if it doesn't exist."""
    structure = next(
        structure_asset_collection().aggregate(
            [{"$match": {"_id": ObjectId(id)}}, {"$limit": 1}]
        ),
        None,
    )
    if structure is None:
        abort(404)
    structure["id"] = structure["_id"]
    return structure


def _load_structure_type_for(structure):
    """Loads the full structure type document a structure is linked to, aborting with 404."""
    structure_type = next(
        config_collection().aggregate(
            [{"$match": {"name": structure["type"]["name"]}}, {"$limit": 1}]
        ),
        None,
    )
    if structure_type is None:
        abort(404)
    return structure_type


def _resource_at(doc, resource, index):
    """Bounds-checked doc[resource][index]; aborts 404 if index is out of range."""
    if not (0 <= index < len(doc[resource])):
        abort(404)
    return doc[resource][index]


def _remove_at(items, index):
    """Bounds-checked removal of items[index]; aborts 404 if index is out of range."""
    if not (0 <= index < len(items)):
        abort(404)
    items.pop(index)


def _mutate_and_redirect(id, field_name, anchor, mutate):
    """Loads the structure, applies mutate(structure), persists structure[field_name],
    redirects back to the given pane anchor on the edit page."""
    structure = _load_structure_or_404(id)
    mutate(structure)
    structure_asset_collection().update_one(
        {"_id": ObjectId(id)}, {"$set": {field_name: structure[field_name]}}
    )
    return redirect(
        url_for(f"ims.{structure_bp.name}.edit", id=id, _anchor=anchor)
    )


# ---------------------------------------------------------------------------
# Metadata
# ---------------------------------------------------------------------------

def _update_metadata_field(structure, field, form):
    """Updates structure["metadata"][field["key"]] from form, if that field's tab was submitted."""
    # ensure key present
    metadata_key = f"metadata_{field["key"].lower().replace(" ", "-")}"
    if metadata_key not in form:
        return
    value = form.get(metadata_key, "").strip()
    # save value back into document
    key = field["key"]
    if field["type"] == "numeric":
        try:
            structure["metadata"][key] = float(value) if value else 0
        except ValueError:
            pass
    elif field["type"] == "bool":
        structure["metadata"][key] = True if value.lower() == "true" else False
    else:
        # field, dropdown, multiline, date all submit a plain string value
        structure["metadata"][key] = value


def _metadata_update(structure, structure_type, index, form):
    filter_keys = structure_type["tabs"][index]["metadata"] if index >= 0 else []
    for field in structure_type["metadata"]:
        if len(filter_keys) == 0 or field["key"] in filter_keys:
            _update_metadata_field(structure, field, form)


@structure_bp.route("/<id>/metadata", defaults={"index": -1}, methods=["POST"])
@structure_bp.route("/<id>/metadata/<int:index>", methods=["POST"])
@authenticate_request("ims-structures-edit")
def metadata_update(id, index):
    structure = _load_structure_or_404(id)
    structure_type = _load_structure_type_for(structure)
    _metadata_update(structure, structure_type, index, request.form)
    structure_asset_collection().update_one(
        {"_id": ObjectId(id)}, {"$set": {"metadata": structure["metadata"]}}
    )
    anchor = request.form.get("redirect_anchor", "overview")
    return redirect(
        url_for(f"ims.{structure_bp.name}.edit", id=id, _anchor=anchor)
    )


# ---------------------------------------------------------------------------
# Segments
# ---------------------------------------------------------------------------

def _segment_add(structure, form):
    name = form.get("segment_name", "").strip()
    if name:
        structure["segments"].append(
            {"name": name, "elements": [], "critical": False}
        )


def _segment_update(structure, index, form):
    segment = _resource_at(structure, "segments", index)
    segment["name"] = form.get("segment_editor_name", "").strip()
    segment["critical"] = True if form.get("segment_editor_critical") == "true" else False


def _segment_element_add(structure, index, form):
    segment = _resource_at(structure, "segments", index)
    new_element = form.get("segment_editor_element_name", "").strip()
    if new_element:
        segment["elements"].append(new_element)


@structure_bp.route("/<id>/segments", methods=["POST"])
@authenticate_request("ims-structures-edit")
def segment_add(id):
    return _mutate_and_redirect(
        id, "segments", "overview", lambda doc: _segment_add(doc, request.form)
    )


@structure_bp.route("/<id>/segments/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-structures-edit")
def segment_remove(id, index):
    return _mutate_and_redirect(
        id, "segments", "overview", lambda doc: _remove_at(doc["segments"], index)
    )


@structure_bp.route("/<id>/segments/<int:index>", methods=["POST"])
@authenticate_request("ims-structures-edit")
def segment_update(id, index):
    return _mutate_and_redirect(
        id,
        "segments",
        "overview",
        lambda doc: _segment_update(doc, index, request.form),
    )


@structure_bp.route("/<id>/segments/<int:index>/elements", methods=["POST"])
@authenticate_request("ims-structures-edit")
def segment_element_add(id, index):
    return _mutate_and_redirect(
        id,
        "segments",
        "overview",
        lambda doc: _segment_element_add(doc, index, request.form),
    )


@structure_bp.route(
    "/<id>/segments/<int:index>/elements/<int:value_index>/remove", methods=["POST"]
)
@authenticate_request("ims-structures-edit")
def segment_element_remove(id, index, value_index):
    return _mutate_and_redirect(
        id,
        "segments",
        "overview",
        lambda doc: _remove_at(_resource_at(doc, "segments", index)["elements"], value_index),
    )

# ---------------------------------------------------------------------------
# Catalogue search
# ---------------------------------------------------------------------------


def _make_mongodb_regex(request,query_name, search_name, search_conditions, data_type):

    if data_type == 'numeric':

        if query_name+"_min" not in request.args and query_name+"_max" not in request.args:
            return

        query_min = request.args.get(query_name+"_min", "").strip()
        query_max = request.args.get(query_name+"_max", "").strip()

        #print(f"query_name=[{query_name}], search_name=[{search_name}], data_type=[{data_type}]")
        #print("query_min"+str(query_min))
        #print("query_max"+str(query_max))
        
        query_min_esc = re.escape(query_min)
        query_max_esc = re.escape(query_max)

        #print("query_min_esc"+str(query_min_esc))
        #print("query_max_esc"+str(query_max_esc))

        search_dict = {}

        try:
            if query_min == "" and query_max == "":
                return
            else:
                if query_min != "" and query_max != "":
                    search_dict['$gte'] = float(query_min_esc)
                    search_dict['$lte'] = float(query_max_esc)
                else:
                    if query_max == "":
                        search_dict['$gte'] = float(query_min_esc)
                    if query_min == "":
                        search_dict['$lte'] = float(query_max_esc)
            search_conditions.append({search_name : search_dict})
        except ValueError:
            return
    elif data_type == 'date':
        
        if query_name+"_min" not in request.args and query_name+"_max" not in request.args:
            return

        query_min = request.args.get(query_name+"_min", "").strip()
        query_max = request.args.get(query_name+"_max", "").strip()

        #print(f"query_name=[{query_name}], search_name=[{search_name}], data_type=[{data_type}]")
        #print("query_min"+str(query_min))
        #print("query_max"+str(query_max))

        search_dict = {}

        try:
            if query_min == "" and query_max == "":
                return
            else:
                if query_min != "" and query_max != "":
                    search_dict['$gte'] = parse_date(query_min)
                    search_dict['$lte'] = parse_date(query_max)
                else:
                    if query_max == "":
                        search_dict['$gte'] = parse_date(query_min)
                    if query_min == "":
                        search_dict['$lte'] = parse_date(query_max)
            search_conditions.append({search_name : search_dict})
        except ValueError:
            return
    else:
        query = request.args.get(query_name, "").strip()

        operator = request.args.get("operator_"+query_name, "").strip()

        #print(f"query_name=[{query_name}], search_name=[{search_name}], data_type=[{data_type}]")
        
        if query != "":

            #pattern = query.replace('*', '.*').replace('?', '.').replace('-', '.*').replace(' ', '.*')
            escaped = re.escape(query)
            #escaped = escaped.replace('*', '.*').replace('?', '.').replace('-', '.*').replace(' ', '.*')

            #print(f"query_name=[{query_name}], search_name=[{search_name}], data_type=[{data_type}]")

            if operator == 'contains':
                pattern = f".*{escaped}.*"
            elif operator == 'starts_with':
                pattern = f"^{escaped}"
            elif operator == 'ends_with':
                pattern = f"{escaped}$"
            elif operator == 'matches':
                pattern = f"^{escaped}$"
            else:
                # default to matches
                pattern = f"^{escaped}$"

            #print(f"query=[{query}], operator=[{operator}]")

    
            if data_type == 'dropdown' or data_type == 'bool':
                
                search_conditions.append({search_name: {'$regex': pattern, '$options': 'i'}})
            elif data_type == 'string' or data_type == 'field':
                search_conditions.append({search_name: {'$regex': pattern, '$options': 'i'}})
            else:
                search_conditions.append({search_name: {'$regex': pattern, '$options': 'i'}})


# ---------------------------------------------------------------------------
# Catalogue, structure add/remove, view & edit (overview)
# ---------------------------------------------------------------------------

def to_mongo_format(py_format):
    """Convert a Java/SimpleDateFormat style format to MongoDB strftime."""
    mapping = {
        'yyyy': '%Y',
        'yy': '%y',
        'MM': '%m',
        'dd': '%d',
        'HH': '%H',
        'mm': '%M',
        'ss': '%S',
        # Add more if needed
    }
    # Replace tokens in order (longest first to avoid partial replacements)
    for token, spec in sorted(mapping.items(), key=lambda x: -len(x[0])):
        py_format = py_format.replace(token, spec)
    return py_format

def _structure_type_lookup_data(structure_type):
    """Returns a list of (key, values) tuples for the given structure type's lookup data."""
    if structure_type is None:
        # look through all structure types to get the union of all zones and subtypes, only used for search
        structure_types = config_collection().find({"type": "structure"})
        structure_types_list = [struct_type["name"] for struct_type in structure_types]
        sub_types = [sub_type["name"] for sub_type in structure_types.distinct("sub_types")]
        zones = [zone for zone in structure_types.distinct("zones")]
        return [
            ("structure_type", structure_types_list),
            ("subtype", sub_types),
            ("zone", zones),
            ("status", ["active", "legacy"])
        ]
    else:
        return [
            ("zone", structure_type["zones"]),
            ("subtype", [sub_type["name"] for sub_type in structure_type["sub_types"]]),
            ("status", ["active", "legacy"])
        ]

def _get_metadata_list(structure_type):
    """Returns a list of metadata fields for the given structure type."""
    if structure_type is None:
        
        pipeline = [
            {"$match": {"type": "structure"}},
            {"$unwind": "$metadata"},
            {"$group": {
                "_id": {
                    "key": "$metadata.key",
                    "label": "$metadata.label",
                    "type" : "$metadata.type",
                    "values" : "$metadata.values",
                    }
            }},
            {"$project": {
                "_id": 0,
                "key": "$_id.key",
                "label": "$_id.label",
                "type": "$_id.type",
                "values": "$_id.values"
            }},
            {"$sort": {"label": 1}},
        ]
        return list(config_collection().aggregate(pipeline))
    else:
        return structure_type["metadata"]
    
@structure_bp.route("/catalog/<structure_type_id>/search")
@structure_bp.route("/catalog/search")
@authenticate_request("ims-structures-catalog")
def search(structure_type_id=None):
    """Returns a searched catalogue/list page for structures, optionally scoped to a structure type."""
    structure_type = (
        _load_structure_type_or_404(structure_type_id) if structure_type_id else None
    )
    match_dict = {"type.name": structure_type["name"]} if structure_type else {}
    search_params = {} # to pass variable to the frontend

    # acquire inputs
    search_conditions = []
    search_params = request.args.to_dict()
    #could clean up search_params to only include the keys we want, but for now just pass all the params back to the frontend

    metadata_list = _get_metadata_list(structure_type)
    selectable_fields = {"metadata": metadata_list}
    selectable_fields["asset"] = [{"key": "owner", "label": "Owner", "type": "field"}, {"key": "manager", "label": "Manager", "type": "field"}]
    selectable_fields["segments"] = [
        {"key": "segment_name", "label": "Segment Name", "type": "field"},
        {"key": "element", "label": "Element", "type": "field"},
    ]

    name_to_db_field = [
        ('tag', 'asset.tag', 'string'),
        ('name', 'asset.name', 'string'),
        ('owner', 'asset.owner', 'string'),
        ('manager', 'asset.manager', 'string'),
        ('zone', 'asset.zone', 'string'),
        ('subtype', 'type.type.name', 'string'),
        ('segment_name', 'segments.name', 'string'),
        ('element', 'segments.elements', 'string'),
        #('status', 'asset.status', 'string'), # still needs implementation , not fully present in data
    ]

    #Build temporary aggregation pipeline to parse the date strings into datetime objects for comparison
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
        #name_to_db_field.append((f'metadata_{metadata["key"].lower().replace(" ", "-")}', f'metadata.{metadata["key"]}', metadata["type"]))
        name_to_db_field.append((f'{metadata["key"]}', f'metadata.{metadata["key"]}', metadata["type"]))

        if metadata["type"] == "date":
            try:

                # could/should check if there is a request for these to be more efficient, 
                # but ultimatley we should change to date format in the database

                format_string = to_mongo_format(metadata["values"][0])
                if format_string == "%Y":
                    date_string = f'metadata.{metadata["key"]}' + "-01-01"
                    format_string = "%Y-%m-%d"

                    convert_date_Fields_pipeline[f'metadata.{metadata["key"]}'+'converted'] = {
                        '$dateFromString': {
                            'dateString': {
                                '$concat': ["$metadata.YearBuilt", "-01-01"]
                            },
                            'format': format_string,
                            'onError': None,
                            'onNull': None
                        }
                    }

                else:
                    convert_date_Fields_pipeline[f'metadata.{metadata["key"]}'+'converted'] = {
                        '$dateFromString': {
                            'dateString': f'metadata.{metadata["key"]}',
                            'format': format_string,
                            'onError': None,
                            'onNull': None
                        }
                    }
            except IndexError:
                convert_date_Fields_pipeline[f'metadata.{metadata["key"]}'+'converted'] = {
                    '$dateFromString': {
                        'dateString': f'metadata.{metadata["key"]}',
                        'format': format_string,
                        'onError': None,
                        'onNull': None
                    }
                }
            
            #projection_stage[f'metadata.{metadata["key"]}'+'converted'] = 0

        

    #print(f"name_to_db_field: {name_to_db_field}")
    # after we've generated name_to_db_field for all the metadata fields, we can now add none metadata fields (owner, and manager)
    #metadata_list.insert(0, {"key": "owner", "label": "Owner", "type": "field"})
    #metadata_list.insert(1, {"key": "manager", "label": "Manager", "type": "field"})
    


    #print(f"metadata_list: {metadata_list}")

    for query_name, search_name, data_type in name_to_db_field:
        
        if data_type == 'date':
            _make_mongodb_regex(request, query_name, search_name+'converted', search_conditions,data_type)
        else:
            _make_mongodb_regex(request, query_name, search_name, search_conditions,data_type)
    

    # search structure types if needed, and add types to structure search conditions
    structure_type_tabs = request.args.get('structure_type_tabs', '').strip()
    if structure_type_tabs != '':

        # check operator for structure_type_tabs, default to contains
        operator = request.args.get("operator_structure_type_tabs", "contains").strip()

        #print(f"structure_type_tabs: {structure_type_tabs}, operator: {operator}")


        structure_type_tabs_regex = re.escape(structure_type_tabs)
        if operator == 'contains':
            structure_type_tabs_regex = f".*{structure_type_tabs_regex}.*"
        elif operator == 'starts_with':
            structure_type_tabs_regex = f"^{structure_type_tabs_regex}"
        elif operator == 'ends_with':
            structure_type_tabs_regex = f"{structure_type_tabs_regex}$"
        elif operator == 'matches':
            structure_type_tabs_regex = f"^{structure_type_tabs_regex}$"
        else:
            # default to matches
            structure_type_tabs_regex = f"^{structure_type_tabs_regex}$"

        #print(f"structure_type_tabs_regex: {structure_type_tabs_regex}")

        pipeline = [
            {"$match": 
                {"type": "structure",
                 "tabs.name": {'$regex': structure_type_tabs_regex, '$options': 'i'}
                 }
             },
            {"$project": {
                "_id": 0,
                "name": 1
            }}
        ]
        structure_type_list = list(config_collection().aggregate(pipeline))
        structure_type_names = [structure_type["name"] for structure_type in structure_type_list]

        #print(f"structure_type_names: {structure_type_names}")

        if len(structure_type_names) > 0:
            search_conditions.append({"type.name": {"$in": structure_type_names}})


    print(f"search_conditions: {search_conditions}")

    if len(search_conditions) > 0:
        match_dict["$and"] = search_conditions

    data = []

    #print(convert_date_Fields_pipeline)

    for structure in structure_asset_collection().aggregate(
        [
            {"$addFields": convert_date_Fields_pipeline},
            {"$match": match_dict},
            {"$project": projection_stage},
            {"$sort": {"name": 1}},
        ]
    ):
        data.append(structure)
        #print(f"structure: {structure}")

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
        lookup_data = lookup_data,
        search_params = search_params,
        selectable_fields = selectable_fields,
    )

@structure_bp.route("/catalog/<structure_type_id>")
@structure_bp.route("/catalog/")
@authenticate_request("ims-structures-catalog")
def catalogue(structure_type_id=None):
    """Returns the catalogue/list page for structures, optionally scoped to a structure type."""
    structure_type = (
        _load_structure_type_or_404(structure_type_id) if structure_type_id else None
    )
    match_dict = {"type.name": structure_type["name"]} if structure_type else {}

    
    data = []
    for structure in structure_asset_collection().aggregate(
        [
            {"$match": match_dict},
            {
                "$project": {
                    "_id": 0,
                    "id": "$_id",
                    "name": 1,
                    "type.name": 1,
                    "type.type.name": 1,
                    "asset": 1,
                    "segments_count": {"$size": "$segments"},
                    "status": 1,
                }
            },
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

    # used for search
    metadata_list = _get_metadata_list(structure_type)
    #metadata_list.insert(0, {"key": "owner", "label": "Owner", "type": "field"})
    #metadata_list.insert(1, {"key": "manager", "label": "Manager", "type": "field"})
    selectable_fields = {"metadata": metadata_list}
    selectable_fields["asset"] = [{"key": "owner", "label": "Owner", "type": "field"}, {"key": "manager", "label": "Manager", "type": "field"}]
    selectable_fields["segments"] = [
        {"key": "segment_name", "label": "Segment Name", "type": "field"},
        {"key": "element", "label": "Element", "type": "field"},
    ]

    return render_template(
        f"{structure_bp.name}/catalogue.html",
        data=data,
        structure_type=structure_type,
        struct_type_id=structure_type_id,
        available_structure_types=available_structure_types,
        lookup_data = lookup_data,
        selectable_fields = selectable_fields,
    )


@structure_bp.route("/<id>/remove", methods=["POST"])
@authenticate_request("ims-structures-edit")
def remove(id):
    structure_asset_collection().delete_one({"_id": ObjectId(id)})
    return redirect(url_for(f"ims.{structure_bp.name}.catalogue"))


@structure_bp.route("/<id>")
@authenticate_request("ims-structures-view")
def view(id):
    structure_data = _load_structure_or_404(id)
    structure_type_data = _load_structure_type_for(structure_data)
    structure_type_data["sections"] = [
        [
            {
                "name": "Overview",
                "type": "custom",
                "template": "structures/widgets/overview.html",
                "order": 0,
            }
        ],
        structure_type_data["tabs"],
    ]
    return render_template(
        f"{structure_bp.name}/view.html",
        id=id,
        structure = structure_data,
        structure_type = structure_type_data,
    )


@structure_bp.route("/edit/", defaults={"id": None}, methods=["GET", "POST"])
@structure_bp.route("/<id>/edit", methods=["GET", "POST"])
@authenticate_request("ims-structures-edit")
def edit(id):
    """Returns the Overview/segments/metadata editor for a structure.

    When id is None this is the "new structure" state: only the Overview tab is
    usable (the template hides everything else until id is set), and its first
    save creates the structure and redirects to its real edit URL.
    """

    # ensure valid paramters
    if id is None:
        if not request.args.get("structure_type_id"):
            return redirect(url_for(f"ims.{structure_bp.name}.catalogue"))
        structure_data = {}
        structure_type_data = _load_structure_type_or_404(request.values.get("structure_type_id"))
    else:
        structure_data = _load_structure_or_404(id)
        structure_type_data = _load_structure_type_for(structure_data)
        # map data in other sections
        structure_data["asset"]["subtype"] = structure_data["type"]["type"]["name"] if "name" in structure_data["type"]["type"] else ""
        structure_data["asset"]["status"] = structure_data["status"] if "status" in structure_data else None

    if request.method == "POST":

        # acquire inputs
        tag = request.form.get("asset_tag")
        name = request.form.get("asset_name")
        owner = request.form.get("asset_owner")
        manager = request.form.get("asset_manager")
        zone = request.form.get("asset_zone")
        subtype = request.form.get("asset_subtype")
        status = request.form.get("asset_status")

        # create
        if id is None:
            new_id = _create_structure(
                structure_type_data["name"], tag, name, owner, manager, zone, subtype, status
            )
            return redirect(
                url_for(f"ims.{structure_bp.name}.edit", id=new_id, _anchor="overview")
            )
        
        # update
        structure_asset_collection().update_one(
            {"_id": ObjectId(id)},
            {
                "$set": {
                    "asset": {"tag": tag, "name": name, "owner": owner, "manager": manager, "zone": zone},
                    "type.type": {"name": None if subtype in (None, "None") else subtype},
                    "status": status
                }
            },
        )
        return redirect(
            url_for(f"ims.{structure_bp.name}.edit", id=id, _anchor="overview")
        )
    
    lookup_data = _structure_type_lookup_data(structure_type_data)

    return render_template(
        f"{structure_bp.name}/edit.html",
        id=id,
        structure=structure_data,
        lookup_data = lookup_data,
        structure_type=structure_type_data,
    )
