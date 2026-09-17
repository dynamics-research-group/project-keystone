from flask import Blueprint, request, redirect, render_template, url_for, abort
from bson import ObjectId

from pbshm.authentication import authenticate_request
from pbshm.ims.db import config_collection

# Create the IMS Blueprint
structure_type_bp = Blueprint(
    "structure_types", __name__, url_prefix="/types", template_folder="templates"
)

# Defines the names used internally and on the page for each metadata type
METADATA_TYPE_SWITCH = {
    "1": ["field", "Text Field"],
    "2": ["numeric", "Numeric"],
    "3": ["dropdown", "Dropdown List"],
    "4": ["bool", "Boolean"],
    "5": ["multiline", "Multiline"],
    "6": ["date", "Date"],
}


# ---------------------------------------------------------------------------
# Helpers shared across every sub-resource (zones, sub_types, metadata, tabs)
# ---------------------------------------------------------------------------


def _create_structure_type(name):
    """Inserts a brand new structure type document, returning its new id."""
    result = config_collection().insert_one(
        {
            "type": "structure",
            "name": name,
            "sub_types": [],
            "zones": [],
            "statuses": [],
            "metadata": [],
            "tabs": [],
            "inspections": {
                "types": [],
                "conditions": [],
                "scales": [],
                "components": [],
            },
            "works": {"statuses": []},
        }
    )
    return result.inserted_id


def _load_structure_type_or_404(id):
    """Loads a structure type document by id, aborting with 404 if it doesn't exist."""
    doc = next(
        config_collection().aggregate(
            [{"$match": {"_id": ObjectId(id)}}, {"$limit": 1}]
        ),
        None,
    )
    if doc is None:
        abort(404)
    return doc


def _resource_at(doc, resource, index):
    if not (0 <= index < len(doc[resource])):
        abort(404)
    return doc[resource][index]


def _remove_at(items, index):
    """Bounds-checked removal of items[index]; aborts 404 if index is out of range."""
    if not (0 <= index < len(items)):
        abort(404)
    items.pop(index)


def _mutate_and_redirect(id, field_name, mutate, anchor=None):
    """Load the underlying document, applies the mutate function and then updates the document"""
    # load document
    document = _load_structure_type_or_404(id)
    # find target by dotted path in field name
    path = field_name.split(".")
    target = document
    for part in path[:-1]:
        target = target[part]
    # mutate the target and update db
    mutate(target)
    config_collection().update_one(
        {"_id": ObjectId(id)}, {"$set": {field_name: target[path[-1]]}}
    )
    # redirect
    return redirect(
        url_for(
            f"ims.{structure_type_bp.name}.edit",
            id=id,
            _anchor=anchor or f"{field_name.replace('.', '_')}_section",
        )
    )


# ---------------------------------------------------------------------------
# Zones
# ---------------------------------------------------------------------------


def _zone_add(doc, form):
    new_zone = form.get("new_zone", "").strip()
    if new_zone and new_zone not in doc["zones"]:
        doc["zones"].append(new_zone)


@structure_type_bp.route("/<id>/zones", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def zone_add(id):
    return _mutate_and_redirect(id, "zones", lambda doc: _zone_add(doc, request.form))


@structure_type_bp.route("/<id>/zones/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def zone_remove(id, index):
    return _mutate_and_redirect(
        id, "zones", lambda doc: _remove_at(doc["zones"], index)
    )


@structure_type_bp.route("/<id>/zones/clear", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def zone_clear(id):
    return _mutate_and_redirect(id, "zones", lambda doc: doc["zones"].clear())


# ---------------------------------------------------------------------------
# Statuses
# ---------------------------------------------------------------------------


def _status_add(doc, form):
    new_status = form.get("new_status", "").strip()
    if new_status and new_status not in doc["statuses"]:
        doc["statuses"].append(new_status)


@structure_type_bp.route("/<id>/statuses", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def status_add(id):
    return _mutate_and_redirect(
        id, "statuses", lambda doc: _status_add(doc, request.form)
    )


@structure_type_bp.route("/<id>/statuses/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def status_remove(id, index):
    return _mutate_and_redirect(
        id, "statuses", lambda doc: _remove_at(doc["statuses"], index)
    )


@structure_type_bp.route("/<id>/statuses/clear", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def status_clear(id):
    return _mutate_and_redirect(id, "statuses", lambda doc: doc["statuses"].clear())


# ---------------------------------------------------------------------------
# Sub-types
# ---------------------------------------------------------------------------


def _subtype_add(doc, form):
    new_subtype_name = form.get("new_subtype", "").strip()
    if new_subtype_name:
        doc["sub_types"].append(new_subtype_name)


@structure_type_bp.route("/<id>/subtypes", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def subtype_add(id):
    return _mutate_and_redirect(
        id, "sub_types", lambda doc: _subtype_add(doc, request.form)
    )


@structure_type_bp.route("/<id>/subtypes/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def subtype_remove(id, index):
    return _mutate_and_redirect(
        id, "sub_types", lambda doc: _remove_at(doc["sub_types"], index)
    )


@structure_type_bp.route("/<id>/subtypes/clear", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def subtype_clear(id):
    return _mutate_and_redirect(id, "sub_types", lambda doc: doc["sub_types"].clear())


# ---------------------------------------------------------------------------
# Metadata
# ---------------------------------------------------------------------------


def _metadata_add(doc, form):
    new_metadata_key = form.get("metadata_key", "").strip()
    new_metadata_label = form.get("metadata_label", "").strip()
    metadata_type = METADATA_TYPE_SWITCH.get(form.get("metadata_selected_option"))
    if new_metadata_key and new_metadata_label and metadata_type:
        doc["metadata"].append(
            {
                "key": new_metadata_key,
                "label": new_metadata_label,
                "type": metadata_type[0],
                "required": bool(form.get("metadata_is_required")),
                "values": [],
            }
        )


def _metadata_update(doc, index, form):
    metadata = _resource_at(doc, "metadata", index)
    metadata["label"] = form.get("metadata_label_update", "").strip()
    if metadata["type"] == "numeric":
        try:
            metadata["values"] = [
                {"key": "min", "value": float(form.get("min", "").strip())},
                {"key": "max", "value": float(form.get("max", "").strip())},
                {"key": "unit", "value": form.get("unit", "").strip()},
            ]
        except ValueError:
            pass
    elif metadata["type"] == "date":
        metadata["values"] = [form.get("date_format", "").strip()]
    elif metadata["type"] == "dropdown":
        for value_index, value in enumerate(metadata["values"]):
            value["label"] = form.get(f"dropdown_item_label_{value_index}", "").strip()


def _metadata_dropdown_value_add(doc, index, form):
    metadata = _resource_at(doc, "metadata", index)
    new_key = form.get("new_dropdown_key", "").strip()
    new_label = form.get("new_dropdown_label", "").strip()
    if new_key and new_label:
        metadata["values"].append({"key": new_key, "label": new_label})


@structure_type_bp.route("/<id>/metadata", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def metadata_add(id):
    return _mutate_and_redirect(
        id, "metadata", lambda doc: _metadata_add(doc, request.form)
    )


@structure_type_bp.route("/<id>/metadata/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def metadata_remove(id, index):
    return _mutate_and_redirect(
        id, "metadata", lambda doc: _remove_at(doc["metadata"], index)
    )


@structure_type_bp.route("/<id>/metadata/clear", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def metadata_clear(id):
    return _mutate_and_redirect(id, "metadata", lambda doc: doc["metadata"].clear())


@structure_type_bp.route("/<id>/metadata/<int:index>", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def metadata_update(id, index):
    return _mutate_and_redirect(
        id, "metadata", lambda doc: _metadata_update(doc, index, request.form)
    )


@structure_type_bp.route("/<id>/metadata/<int:index>/values", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def metadata_value_add(id, index):
    return _mutate_and_redirect(
        id,
        "metadata",
        lambda doc: _metadata_dropdown_value_add(doc, index, request.form),
    )


@structure_type_bp.route(
    "/<id>/metadata/<int:index>/values/<int:value_index>/remove", methods=["POST"]
)
@authenticate_request("ims-structure-types-edit")
def metadata_value_remove(id, index, value_index):
    return _mutate_and_redirect(
        id,
        "metadata",
        lambda doc: _remove_at(
            _resource_at(doc, "metadata", index)["values"], value_index
        ),
    )


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------


def _renumber_tabs(tabs):
    for index, tab in enumerate(tabs):
        tab["order"] = index + 1


def _tab_add(doc, form):
    new_tab_name = form.get("tab_name", "").strip()
    tab_type = form.get("tab_type_selected_option")
    if not new_tab_name:
        return
    new_tab = {"name": new_tab_name, "type": tab_type, "order": len(doc["tabs"]) + 1}
    if tab_type == "metadata":
        new_tab["metadata"] = []
    elif tab_type == "custom":
        new_tab["template"] = ""
    doc["tabs"].append(new_tab)


def _tab_update(doc, index, form):
    tab = _resource_at(doc, "tabs", index)
    tab["name"] = form.get("tab_name_update", "").strip()
    if tab.get("type") == "custom":
        tab["template"] = form.get("tab_template_update", "").strip()


def _tab_metadata_add(doc, index, form):
    tab = _resource_at(doc, "tabs", index)
    metadata_key = form.get("tab_metadata_selected_option")
    if tab.get("type") == "metadata" and metadata_key:
        tab["metadata"].append(metadata_key)


def _tab_metadata_remove(doc, index, value_index):
    tab = _resource_at(doc, "tabs", index)
    if tab.get("type") != "metadata":
        abort(404)
    _remove_at(tab["metadata"], value_index)


def _move_tab(doc, index, offset):
    tabs = doc["tabs"]
    target = index + offset
    if 0 <= target < len(tabs):
        tabs[index], tabs[target] = tabs[target], tabs[index]
        _renumber_tabs(tabs)


@structure_type_bp.route("/<id>/tabs", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def tab_add(id):
    return _mutate_and_redirect(id, "tabs", lambda doc: _tab_add(doc, request.form))


@structure_type_bp.route("/<id>/tabs/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def tab_remove(id, index):
    def mutate(doc):
        _remove_at(doc["tabs"], index)
        _renumber_tabs(doc["tabs"])

    return _mutate_and_redirect(id, "tabs", mutate)


@structure_type_bp.route("/<id>/tabs/clear", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def tab_clear(id):
    return _mutate_and_redirect(id, "tabs", lambda doc: doc["tabs"].clear())


@structure_type_bp.route("/<id>/tabs/<int:index>", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def tab_update(id, index):
    return _mutate_and_redirect(
        id, "tabs", lambda doc: _tab_update(doc, index, request.form)
    )


@structure_type_bp.route("/<id>/tabs/<int:index>/move-up", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def tab_move_up(id, index):
    return _mutate_and_redirect(id, "tabs", lambda doc: _move_tab(doc, index, -1))


@structure_type_bp.route("/<id>/tabs/<int:index>/move-down", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def tab_move_down(id, index):
    return _mutate_and_redirect(id, "tabs", lambda doc: _move_tab(doc, index, 1))


@structure_type_bp.route("/<id>/tabs/<int:index>/metadata", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def tab_metadata_add(id, index):
    return _mutate_and_redirect(
        id, "tabs", lambda doc: _tab_metadata_add(doc, index, request.form)
    )


@structure_type_bp.route(
    "/<id>/tabs/<int:index>/metadata/<int:value_index>/remove", methods=["POST"]
)
@authenticate_request("ims-structure-types-edit")
def tab_metadata_remove(id, index, value_index):
    return _mutate_and_redirect(
        id, "tabs", lambda doc: _tab_metadata_remove(doc, index, value_index)
    )


# ---------------------------------------------------------------------------
# Inspections: Types
# ---------------------------------------------------------------------------


def _inspection_type_add(doc, form):
    name = form.get("inspection_type_name", "").strip()
    try:
        period = int(form.get("inspection_type_period", "").strip())
    except ValueError:
        return
    if name:
        doc["types"].append({"name": name, "period": period})


def _inspection_type_update(doc, index, form):
    inspection_type = _resource_at(doc, "types", index)
    inspection_type["name"] = form.get("inspection_type_name_update", "").strip()
    try:
        inspection_type["period"] = int(
            form.get("inspection_type_period_update", "").strip()
        )
    except ValueError:
        pass


@structure_type_bp.route("/<id>/inspections/types", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_type_add(id):
    return _mutate_and_redirect(
        id,
        "inspections.types",
        lambda doc: _inspection_type_add(doc, request.form),
        anchor="types_section",
    )


@structure_type_bp.route("/<id>/inspections/types/<int:index>", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_type_update(id, index):
    return _mutate_and_redirect(
        id,
        "inspections.types",
        lambda doc: _inspection_type_update(doc, index, request.form),
        anchor="types_section",
    )


@structure_type_bp.route("/<id>/inspections/types/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_type_remove(id, index):
    return _mutate_and_redirect(
        id,
        "inspections.types",
        lambda doc: _remove_at(doc["types"], index),
        anchor="types_section",
    )


@structure_type_bp.route("/<id>/inspections/types/clear", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_type_clear(id):
    return _mutate_and_redirect(
        id,
        "inspections.types",
        lambda doc: doc["types"].clear(),
        anchor="types_section",
    )


# ---------------------------------------------------------------------------
# Inspections: Conditions & Scales
#
# Both are "named option groups" (a name + an ordered list of {name, value} options)
# with identical behavior, differing only in which doc["..."] list they live in and
# the form field-name prefix used. Shared here; Flask routes stay separate per
# resource (below) so url_for() endpoint names stay explicit for the templates.
# ---------------------------------------------------------------------------


def _inspection_option_group_add(doc, resource, form):
    name = form.get("option_group_name", "").strip()
    key = "".join([c for c in name.lower() if c.isalnum()])
    if name:
        doc[resource].append({"key": key, "name": name, "options": []})


def _inspection_option_group_update(doc, resource, index, form):
    group = _resource_at(doc, resource, index)
    group["name"] = form.get("option_group_name_update", "").strip()
    for option_index, option in enumerate(group["options"]):
        name = form.get(f"option_group_option_name_update_{option_index}", "").strip()
        if name:
            option["name"] = name
        try:
            option["value"] = int(
                form.get(f"option_group_option_value_update_{option_index}", "").strip()
            )
        except ValueError:
            pass


def _inspection_option_group_option_add(doc, resource, index, form):
    group = _resource_at(doc, resource, index)
    name = form.get("option_group_option_name", "").strip()
    try:
        value = int(form.get("option_group_option_value", "").strip())
    except ValueError:
        return
    if name:
        next_order = (
            max((option["order"] for option in group["options"]), default=0) + 1
        )
        group["options"].append({"name": name, "value": value, "order": next_order})


def _move_option_group_option(doc, resource, index, value_index, offset):
    group = _resource_at(doc, resource, index)
    options = group["options"]
    if not (0 <= value_index < len(options)):
        abort(404)
    current = options[value_index]
    sorted_options = sorted(options, key=lambda option: option["order"])
    pos = sorted_options.index(current)
    target_pos = pos + offset
    if 0 <= target_pos < len(sorted_options):
        neighbor = sorted_options[target_pos]
        current["order"], neighbor["order"] = neighbor["order"], current["order"]


# --- Conditions routes ---


@structure_type_bp.route("/<id>/inspections/conditions", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_condition_add(id):
    return _mutate_and_redirect(
        id,
        "inspections.conditions",
        lambda doc: _inspection_option_group_add(doc, "conditions", request.form),
        anchor="conditions_section",
    )


@structure_type_bp.route("/<id>/inspections/conditions/<int:index>", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_condition_update(id, index):
    return _mutate_and_redirect(
        id,
        "inspections.conditions",
        lambda doc: _inspection_option_group_update(
            doc, "conditions", index, request.form
        ),
        anchor="conditions_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/conditions/<int:index>/remove", methods=["POST"]
)
@authenticate_request("ims-structure-types-edit")
def inspection_condition_remove(id, index):
    return _mutate_and_redirect(
        id,
        "inspections.conditions",
        lambda doc: _remove_at(doc["conditions"], index),
        anchor="conditions_section",
    )


@structure_type_bp.route("/<id>/inspections/conditions/clear", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_condition_clear(id):
    return _mutate_and_redirect(
        id,
        "inspections.conditions",
        lambda doc: doc["conditions"].clear(),
        anchor="conditions_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/conditions/<int:index>/options", methods=["POST"]
)
@authenticate_request("ims-structure-types-edit")
def inspection_condition_option_add(id, index):
    return _mutate_and_redirect(
        id,
        "inspections.conditions",
        lambda doc: _inspection_option_group_option_add(
            doc, "conditions", index, request.form
        ),
        anchor="conditions_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/conditions/<int:index>/options/<int:value_index>/remove",
    methods=["POST"],
)
@authenticate_request("ims-structure-types-edit")
def inspection_condition_option_remove(id, index, value_index):
    return _mutate_and_redirect(
        id,
        "inspections.conditions",
        lambda doc: _remove_at(
            _resource_at(doc, "conditions", index)["options"], value_index
        ),
        anchor="conditions_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/conditions/<int:index>/options/<int:value_index>/move-up",
    methods=["POST"],
)
@authenticate_request("ims-structure-types-edit")
def inspection_condition_option_move_up(id, index, value_index):
    return _mutate_and_redirect(
        id,
        "inspections.conditions",
        lambda doc: _move_option_group_option(
            doc, "conditions", index, value_index, -1
        ),
        anchor="conditions_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/conditions/<int:index>/options/<int:value_index>/move-down",
    methods=["POST"],
)
@authenticate_request("ims-structure-types-edit")
def inspection_condition_option_move_down(id, index, value_index):
    return _mutate_and_redirect(
        id,
        "inspections.conditions",
        lambda doc: _move_option_group_option(doc, "conditions", index, value_index, 1),
        anchor="conditions_section",
    )


# --- Scales routes ---


@structure_type_bp.route("/<id>/inspections/scales", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_scale_add(id):
    return _mutate_and_redirect(
        id,
        "inspections.scales",
        lambda doc: _inspection_option_group_add(doc, "scales", request.form),
        anchor="scales_section",
    )


@structure_type_bp.route("/<id>/inspections/scales/<int:index>", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_scale_update(id, index):
    return _mutate_and_redirect(
        id,
        "inspections.scales",
        lambda doc: _inspection_option_group_update(doc, "scales", index, request.form),
        anchor="scales_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/scales/<int:index>/remove", methods=["POST"]
)
@authenticate_request("ims-structure-types-edit")
def inspection_scale_remove(id, index):
    return _mutate_and_redirect(
        id,
        "inspections.scales",
        lambda doc: _remove_at(doc["scales"], index),
        anchor="scales_section",
    )


@structure_type_bp.route("/<id>/inspections/scales/clear", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_scale_clear(id):
    return _mutate_and_redirect(
        id,
        "inspections.scales",
        lambda doc: doc["scales"].clear(),
        anchor="scales_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/scales/<int:index>/options", methods=["POST"]
)
@authenticate_request("ims-structure-types-edit")
def inspection_scale_option_add(id, index):
    return _mutate_and_redirect(
        id,
        "inspections.scales",
        lambda doc: _inspection_option_group_option_add(
            doc, "scales", index, request.form
        ),
        anchor="scales_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/scales/<int:index>/options/<int:value_index>/remove",
    methods=["POST"],
)
@authenticate_request("ims-structure-types-edit")
def inspection_scale_option_remove(id, index, value_index):
    return _mutate_and_redirect(
        id,
        "inspections.scales",
        lambda doc: _remove_at(
            _resource_at(doc, "scales", index)["options"], value_index
        ),
        anchor="scales_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/scales/<int:index>/options/<int:value_index>/move-up",
    methods=["POST"],
)
@authenticate_request("ims-structure-types-edit")
def inspection_scale_option_move_up(id, index, value_index):
    return _mutate_and_redirect(
        id,
        "inspections.scales",
        lambda doc: _move_option_group_option(doc, "scales", index, value_index, -1),
        anchor="scales_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/scales/<int:index>/options/<int:value_index>/move-down",
    methods=["POST"],
)
@authenticate_request("ims-structure-types-edit")
def inspection_scale_option_move_down(id, index, value_index):
    return _mutate_and_redirect(
        id,
        "inspections.scales",
        lambda doc: _move_option_group_option(doc, "scales", index, value_index, 1),
        anchor="scales_section",
    )


# ---------------------------------------------------------------------------
# Inspections: Components
# ---------------------------------------------------------------------------


def _inspection_component_add(doc, form):
    name = form.get("inspection_component_name", "").strip()
    if name:
        doc["components"].append(
            {
                "name": name,
                "scales": [],
                "include_in_calculations": bool(
                    form.get("inspection_component_include_in_calculations")
                ),
            }
        )


def _inspection_component_update(doc, index, form):
    component = _resource_at(doc, "components", index)
    component["name"] = form.get("inspection_component_name_update", "").strip()
    component["include_in_calculations"] = bool(
        form.get("inspection_component_include_in_calculations_update")
    )


def _inspection_component_scale_add(doc, index, form):
    component = _resource_at(doc, "components", index)
    scale_key = form.get("inspection_component_scale_key", "").strip()
    try:
        value = int(form.get("inspection_component_scale_value", "").strip())
    except ValueError:
        return
    if scale_key and not any(
        scale["key"] == scale_key for scale in component["scales"]
    ):
        component["scales"].append({"key": scale_key, "value": value})


@structure_type_bp.route("/<id>/inspections/components", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_component_add(id):
    return _mutate_and_redirect(
        id,
        "inspections.components",
        lambda doc: _inspection_component_add(doc, request.form),
        anchor="components_section",
    )


@structure_type_bp.route("/<id>/inspections/components/<int:index>", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_component_update(id, index):
    return _mutate_and_redirect(
        id,
        "inspections.components",
        lambda doc: _inspection_component_update(doc, index, request.form),
        anchor="components_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/components/<int:index>/remove", methods=["POST"]
)
@authenticate_request("ims-structure-types-edit")
def inspection_component_remove(id, index):
    return _mutate_and_redirect(
        id,
        "inspections.components",
        lambda doc: _remove_at(doc["components"], index),
        anchor="components_section",
    )


@structure_type_bp.route("/<id>/inspections/components/clear", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def inspection_component_clear(id):
    return _mutate_and_redirect(
        id,
        "inspections.components",
        lambda doc: doc["components"].clear(),
        anchor="components_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/components/<int:index>/scales", methods=["POST"]
)
@authenticate_request("ims-structure-types-edit")
def inspection_component_scale_add(id, index):
    return _mutate_and_redirect(
        id,
        "inspections.components",
        lambda doc: _inspection_component_scale_add(doc, index, request.form),
        anchor="components_section",
    )


@structure_type_bp.route(
    "/<id>/inspections/components/<int:index>/scales/<int:value_index>/remove",
    methods=["POST"],
)
@authenticate_request("ims-structure-types-edit")
def inspection_component_scale_remove(id, index, value_index):
    return _mutate_and_redirect(
        id,
        "inspections.components",
        lambda doc: _remove_at(
            _resource_at(doc, "components", index)["scales"], value_index
        ),
        anchor="components_section",
    )


# ---------------------------------------------------------------------------
# Works: Statuses
# ---------------------------------------------------------------------------


def _work_status_add(doc, form):
    name = form.get("work_status_name", "").strip()
    if name:
        key = "".join([c for c in name.lower() if c.isalnum()])
        doc["statuses"].append({"key": key, "name": name})


def _work_status_update(doc, index, form):
    status = _resource_at(doc, "statuses", index)
    status["name"] = form.get("work_status_name_update", "").strip()


@structure_type_bp.route("/<id>/works/statuses", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def work_status_add(id):
    return _mutate_and_redirect(
        id,
        "works.statuses",
        lambda doc: _work_status_add(doc, request.form),
        anchor="work_statuses_section",
    )


@structure_type_bp.route("/<id>/works/statuses/<int:index>", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def work_status_update(id, index):
    return _mutate_and_redirect(
        id,
        "works.statuses",
        lambda doc: _work_status_update(doc, index, request.form),
        anchor="work_statuses_section",
    )


@structure_type_bp.route("/<id>/works/statuses/<int:index>/remove", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def work_status_remove(id, index):
    return _mutate_and_redirect(
        id,
        "works.statuses",
        lambda doc: _remove_at(doc["statuses"], index),
        anchor="work_statuses_section",
    )


@structure_type_bp.route("/<id>/works/statuses/clear", methods=["POST"])
@authenticate_request("ims-structure-types-edit")
def work_status_clear(id):
    return _mutate_and_redirect(
        id,
        "works.statuses",
        lambda doc: doc["statuses"].clear(),
        anchor="work_statuses_section",
    )


# ---------------------------------------------------------------------------
# Catalogue & top-level edit (descriptor/name + page render)
# ---------------------------------------------------------------------------


@structure_type_bp.route("/catalogue")
@authenticate_request("ims-structure-types-catalogue")
def catalogue():
    """Return a Flask template to a List page for Structure types in the database.

    The function allow for interactions with the given the set of structures types in
    the database

    This includes:
        -adding a new structure
        -removing a structure type

    Return:
        str: the rendered HTML context for the list structures types page

    """
    # get the list of structure types from database to pass to page
    data = []
    for structure in config_collection().aggregate(
        [
            {"$match": {"type": "structure"}},
            {
                "$project": {
                    "_id": 0,
                    "id": "$_id",
                    "name": 1,
                    "sub_types.name": 1,
                    "metadata_count": {"$size": "$metadata"},
                    "tabs.name": 1,
                    "inspections.types.name": 1,
                    "zones": 1,
                }
            },
            {"$sort": {"name": 1}},
        ]
    ):
        data.append(structure)

    return render_template(f"{structure_type_bp.name}/catalogue.html", data=data)


@structure_type_bp.route("/edit/", defaults={"id": None}, methods=["GET", "POST"])
@structure_type_bp.route("/<id>/edit", methods=["GET", "POST"])
@authenticate_request("ims-structure-types-edit")
def edit(id):
    """Return a Flask template to a Edit page for Structure types, given the id of the structure
    type in question.

    On GET, renders the editor. On POST, creates a structure type (when no id is given) or
    updates the existing one's name/descriptor. Every other sub-resource (zones, sub-types,
    metadata, tabs) is handled by its own dedicated route below, e.g. POST .../zones,
    POST .../tabs/<index>/move-up, etc.

    Args:
        id (MongoDB objectID string): The ID string of the structure type which links all similar
                                        structures

    Return:
        str: the rendered HTML context for the view structures page

    """
    if id is None or len(id) == 0:
        current_structure_type_json = None
    else:
        current_structure_type_json = _load_structure_type_or_404(id)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if id is None or len(id) == 0:
            new_id = _create_structure_type(name)
            return redirect(
                url_for(
                    f"ims.{structure_type_bp.name}.edit",
                    id=new_id,
                    _anchor="name_section",
                )
            )
        config_collection().update_one({"_id": ObjectId(id)}, {"$set": {"name": name}})
        return redirect(
            url_for(f"ims.{structure_type_bp.name}.edit", id=id, _anchor="name_section")
        )

    return render_template(
        f"{structure_type_bp.name}/edit.html",
        current_structure_type_json=current_structure_type_json,
        metadata_type_switch=METADATA_TYPE_SWITCH,
        id=id,
    )


@structure_type_bp.route("/<id>/remove", methods=["POST"])
@authenticate_request("ims-structure-types-remove")
def remove(id):
    if id and len(id) > 0:
        config_collection().delete_one({"_id": ObjectId(id)})
        return redirect(url_for(f"ims.{structure_type_bp.name}.catalogue"))
