from flask import Blueprint

from pbshm.db import user_collection

from pbshm.ims.db import (
    config_collection,
    structure_collection,
    inspection_collection,
    work_collection,
)

# Create Search Blueprint
search_bp = Blueprint(
    "search", __name__, url_prefix="/search", template_folder="templates"
)


def _label_to_key(path: str) -> dict:
    """Convert label to key

    Args:
        path (str): document field path

    Returns:
        dict: expression dictionary
    """
    return {
        "$toLower": {"$replaceAll": {"input": path, "find": " ", "replacement": "-"}}
    }


# Entity Collections
ENTITY_COLLECTION = {
    "structure_types": (config_collection, [{"$match": {"type": "structure"}}]),
    "structures": (structure_collection, []),
    "inspections": (inspection_collection, []),
    "works": (work_collection, []),
    "users": (user_collection, []),
}

# Entity Relationships
ENTITY_RELATIONSHIPS = {
    "structures": {
        "inspections": [{"source": "asset.name", "target": "asset.name"}],
        "works": [{"source": "asset.name", "target": "asset.name"}],
    },
    "inspections": {
        "structures": [{"source": "asset.name", "target": "asset.name"}],
        "works": [
            {"source": "asset.name", "target": "asset.name"},
            {"source": "date", "target": "inspection.date"},
        ],
    },
    "works": {
        "structures": [{"source": "asset.name", "target": "asset.name"}],
        "inspections": [
            {"source": "asset.name", "target": "asset.name"},
            {"source": "inspection.date", "target": "date"},
        ],
    },
}

# Dynamic Metadata
DYNAMIC_METADATA = {
    "structure_types.conditions": {
        "source": "structure_types",
        "unwind": ["inspections.conditions"],
        "key": "$inspections.conditions.key",
        "label": "$inspections.conditions.name",
        "values": {
            "unwind": ["inspections.conditions.options"],
            "key": "$inspections.conditions.options.value",
            "label": "$inspections.conditions.options.name",
        },
    },
    "structure_types.scales": {
        "source": "structure_types",
        "unwind": ["inspections.scales"],
        "key": "$inspections.scales.key",
        "label": "$inspections.scales.name",
        "values": {
            "unwind": ["inspections.scales.options"],
            "key": "$inspections.scales.options.value",
            "label": "$inspections.scales.options.name",
        },
    },
}

# Searchable Metadata
SEARCHABLE_METADATA = {
    "structures": {
        "asset.tag": {"label": "Tag", "type": "string"},
        "asset.name": {"label": "Name", "type": "string"},
        "asset.owner": {"label": "Owner", "type": "string"},
        "asset.manager": {"label": "Manager", "type": "string"},
        "asset.zone": {
            "label": "Zone",
            "type": "string",
            "values": {
                "source": "structure_types",
                "unwind": ["zones"],
                "key": _label_to_key("$zones"),
                "label": "$zones",
            },
        },
        "type.name": {
            "label": "Type",
            "type": "string",
            "values": {"source": "structure_types", "key": "$name", "label": "$name"},
        },
        "type.type.name": {
            "label": "Sub-Type",
            "type": "string",
            "values": {
                "source": "structure_types",
                "unwind": ["sub_types"],
                "key": _label_to_key("$sub_types"),
                "label": "$sub_types",
            },
        },
        "status": {
            "label": "Status",
            "type": "string",
            "values": {
                "source": "structure_types",
                "unwind": ["statuses"],
                "key": _label_to_key("$statuses"),
                "label": "$statuses",
            },
        },
        "segments.component": {
            "label": "Component",
            "type": "string",
            "values": {
                "source": "structure_types",
                "unwind": ["inspections.components"],
                "key": _label_to_key("$inspections.components.name"),
                "label": "$inspections.components.name",
            },
        },
    },
    "inspections": {
        "asset.name": {"label": "Structure", "type": "string"},
        "inspector": {
            "label": "Inspector",
            "type": "string",
            "values": {
                "source": "users",
                "key": _label_to_key("$emailAddress"),
                "label": {"$concat": ["$firstName", " ", "$secondName"]},
            },
        },
        "date": {"label": "Date", "type": "date"},
        "type": {
            "label": "Type",
            "type": "string",
            "values": {
                "source": "structure_types",
                "unwind": ["inspections.types"],
                "key": _label_to_key("$inspections.types.name"),
                "label": "$inspections.types.name",
            },
        },
        "comments": {"label": "Comments", "type": "string"},
        "segments.comments": {"label": "Segment Comments", "type": "string"},
        "segments.conditions": {
            "label": "Condition",
            "type": "int",
            "values": {"dynamic": "structure_types.conditions"},
        },
        "segments.scales": {
            "label": "Scale",
            "type": "int",
            "values": {"dynamic": "structure_types.scales"},
        },
    },
    "works": {
        "asset.name": {"label": "Structure", "type": "string"},
        "inspection.date": {"label": "Inspection Report Date", "type": "date"},
        "planner": {
            "label": "Planner",
            "type": "string",
            "values": {
                "source": "users",
                "key": _label_to_key("$emailAddress"),
                "label": {"$concat": ["$firstName", " ", "$secondName"]},
            },
        },
        "date": {"label": "Date", "type": "date"},
        "status": {
            "label": "Status",
            "type": "string",
            "values": {
                "source": "structure_types",
                "unwind": ["works.statuses"],
                "key": _label_to_key("$works.statuses.name"),
                "label": "$works.statuses.name",
            },
        },
        "comments": {"label": "Comments", "type": "string"},
        "contractor.name": {"label": "Contractor Name", "type": "string"},
        "contractor.contact": {"label": "Contractor Contact", "type": "string"},
        "stages.estimated.date": {"label": "Estimated Date", "type": "date"},
        "stages.estimated.cost": {"label": "Estimated Cost", "type": "decimal"},
        "stages.estimated.handler": {
            "label": "Estimated Handler",
            "type": "string",
            "values": {
                "source": "users",
                "key": _label_to_key("$emailAddress"),
                "label": {"$concat": ["$firstName", " ", "$secondName"]},
            },
        },
        "stages.quoted.date": {"label": "Quoted Date", "type": "date"},
        "stages.quoted.cost": {"label": "Quoted Cost", "type": "decimal"},
        "stages.quoted.handler": {
            "label": "Quoted Handler",
            "type": "string",
            "values": {
                "source": "users",
                "key": _label_to_key("$emailAddress"),
                "label": {"$concat": ["$firstName", " ", "$secondName"]},
            },
        },
        "stages.completed.date": {"label": "Completed Date", "type": "date"},
        "stages.completed.cost": {"label": "Completed Cost", "type": "decimal"},
        "stages.completed.handler": {
            "label": "Completed Handler",
            "type": "string",
            "values": {
                "source": "users",
                "key": _label_to_key("$emailAddress"),
                "label": {"$concat": ["$firstName", " ", "$secondName"]},
            },
        },
        "segments.assessed.conditions": {
            "label": "Assessed Condition",
            "type": "int",
            "values": {"dynamic": "structure_types.conditions"},
        },
        "segments.assessed.scales": {
            "label": "Assessed Scale",
            "type": "int",
            "values": {"dynamic": "structure_types.scales"},
        },
        "segments.proposed.comments": {
            "label": "Segment Proposed Comments",
            "type": "string",
        },
        "segments.proposed.conditions": {
            "label": "Proposed Condition",
            "type": "int",
            "values": {"dynamic": "structure_types.conditions"},
        },
    },
}


# Helper Methods
def _load_values(values: dict) -> list[dict]:
    """Load real key label pair values from a value object

    Args:
        values (dict): values dictionary

    Returns:
        list[dict]: a list of key label pairs
    """
    collection, aggregates = ENTITY_COLLECTION[values["source"]]
    data = []
    for value in collection().aggregate(
        aggregates
        + [{"$unwind": f"${path}"} for path in values.get("unwind", [])]
        + ([{"$match": {"$expr": values["match"]}}] if "match" in values else [])
        + [
            {"$group": {"_id": {"key": values["key"], "label": values["label"]}}},
            {"$match": {"_id.key": {"$nin": [None, ""]}}},
            {"$sort": {"_id.label": 1}},
            {"$group": {"_id": "$_id.key", "label": {"$first": "$_id.label"}}},
            {"$project": {"_id": 0, "key": "$_id", "label": 1}},
            {"$sort": {"label": 1}},
        ]
    ):
        data.append(value)
    return data


def _expand_dynamic_field(path: str, field: dict) -> dict:
    """Expand dynamic metadata field into standard field with values

    Args:
        path (str): parent path for standard fields to be prefixed with
        field (dict): field dictionary

    Returns:
        dict: dictionary of standard searchable fields
    """
    dynamic = DYNAMIC_METADATA[field["values"]["dynamic"]]
    unwind = dynamic.get("unwind", []) + dynamic["values"].get("unwind", [])
    fields = {}
    for definition in _load_values(dynamic | {"unwind": unwind}):
        fields[f"{path}.{definition["key"]}"] = {
            "label": f"{field["label"]}: {definition["label"]}",
            "type": field["type"],
            "values": {
                "source": dynamic["source"],
                "unwind": unwind,
                "match": {"$eq": [dynamic["key"], definition["key"]]},
                "key": dynamic["values"]["key"],
                "label": dynamic["values"]["label"],
            },
            "mapping": {"path": path, "key": definition["key"]},
        }
    return fields


def _generate_searchable_metadata() -> dict:
    """Generate searchable metadata

    Returns:
        dict: dictionary of metadata
    """
    metadata = {}
    for entity in SEARCHABLE_METADATA:
        metadata[entity] = {}
        for path in SEARCHABLE_METADATA[entity]:
            # expand any dynamic fields into standard
            field = SEARCHABLE_METADATA[entity][path]
            fields = (
                _expand_dynamic_field(path, field)
                if "values" in field and "dynamic" in field["values"]
                else {path: field}
            )
            # load real-world values for values fields
            for field_path in fields:
                metadata[entity][field_path] = fields[field_path] | (
                    {"values": _load_values(fields[field_path]["values"])}
                    if "values" in fields[field_path]
                    else {}
                )
    return metadata


# Flask Variables
@search_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["searchable_metadata"] = _generate_searchable_metadata
