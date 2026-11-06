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
        "asset.tag": {"type": "string"},
        "asset.name": {"type": "string"},
        "asset.owner": {"type": "string"},
        "asset.manager": {"type": "string"},
        "asset.zone": {
            "type": "string",
            "values": {
                "source": "structure_types",
                "unwind": ["zones"],
                "key": _label_to_key("$zones"),
                "label": "$zones",
            },
        },
        "type.name": {
            "type": "string",
            "values": {"source": "structure_types", "key": "$name", "label": "$name"},
        },
        "type.type.name": {
            "type": "string",
            "values": {
                "source": "structure_types",
                "unwind": ["sub_types"],
                "key": _label_to_key("$sub_types"),
                "label": "$sub_types",
            },
        },
        "status": {
            "type": "string",
            "values": {
                "source": "structure_types",
                "unwind": ["statuses"],
                "key": _label_to_key("$statuses"),
                "label": "$statuses",
            },
        },
        "segments.component": {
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
        "asset.name": {"type": "string"},
        "inspector": {
            "type": "string",
            "values": {
                "source": "users",
                "key": _label_to_key("$emailAddress"),
                "label": {"$concat": ["$firstName", " ", "$secondName"]},
            },
        },
        "date": {"type": "date"},
        "type": {
            "type": "string",
            "values": {
                "source": "structure_types",
                "unwind": ["inspections.types"],
                "key": _label_to_key("$inspections.types.name"),
                "label": "$inspections.types.name",
            },
        },
        "comments": {"type": "string"},
        "segments.comments": {"type": "string"},
        "segments.conditions": {
            "type": "int",
            "values": {"dynamic": "structure_types.conditions"},
        },
        "segments.scales": {
            "type": "int",
            "values": {"dynamic": "structure_types.scales"},
        },
    },
    "works": {
        "asset.name": {"type": "string"},
        "inspection.date": {"type": "date"},
        "planner": {
            "type": "string",
            "values": {
                "source": "users",
                "key": _label_to_key("$emailAddress"),
                "label": {"$concat": ["$firstName", " ", "$secondName"]},
            },
        },
        "date": {"type": "date"},
        "status": {
            "type": "string",
            "values": {
                "source": "structure_types",
                "unwind": ["works.statuses"],
                "key": _label_to_key("$works.statuses.name"),
                "label": "$works.statuses.name",
            },
        },
        "comments": {"type": "string"},
        "contractor.name": {"type": "string"},
        "contractor.contact": {"type": "string"},
        "stages.estimated.date": {"type": "date"},
        "stages.estimated.cost": {"type": "decimal"},
        "stages.estimated.handler": {
            "type": "string",
            "values": {
                "source": "users",
                "key": _label_to_key("$emailAddress"),
                "label": {"$concat": ["$firstName", " ", "$secondName"]},
            },
        },
        "stages.quoted.date": {"type": "date"},
        "stages.quoted.cost": {"type": "decimal"},
        "stages.quoted.handler": {
            "type": "string",
            "values": {
                "source": "users",
                "key": _label_to_key("$emailAddress"),
                "label": {"$concat": ["$firstName", " ", "$secondName"]},
            },
        },
        "stages.completed.date": {"type": "date"},
        "stages.completed.cost": {"type": "decimal"},
        "stages.completed.handler": {
            "type": "string",
            "values": {
                "source": "users",
                "key": _label_to_key("$emailAddress"),
                "label": {"$concat": ["$firstName", " ", "$secondName"]},
            },
        },
        "segments.assessed.conditions": {
            "type": "int",
            "values": {"dynamic": "structure_types.conditions"},
        },
        "segments.assessed.scales": {
            "type": "int",
            "values": {"dynamic": "structure_types.scales"},
        },
        "segments.proposed.comments": {
            "type": "string",
        },
        "segments.proposed.conditions": {
            "type": "int",
            "values": {"dynamic": "structure_types.conditions"},
        },
    },
}


# Metadata Language
METADATA_LANGUAGE = {
    "en-GB": {
        "sentence": {
            "start": "I want to search for",
            "clause": "that",
            "join": "and",
            "alternative": "or",
            "range": "and",
        },
        "entities": {
            "structures": {
                "article": "a",
                "singular": "structure",
                "plural": "structures",
            },
            "inspections": {
                "article": "an",
                "singular": "inspection report",
                "plural": "inspection reports",
            },
            "works": {
                "article": "a",
                "singular": "work order",
                "plural": "work orders",
            },
        },
        "operators": {
            "string": {
                "contains": "containing",
                "starts_with": "starting with",
                "ends_with": "ending with",
                "matches": "matching",
            },
            "date": {
                "on": "on",
                "before": "before",
                "after": "after",
                "between": "between",
            },
            "int": {
                "equals": "equal to",
                "less_than": "less than",
                "more_than": "more than",
                "between": "between",
            },
            "decimal": {
                "equals": "equal to",
                "less_than": "less than",
                "more_than": "more than",
                "between": "between",
            },
        },
        "fields": {
            "structures": {
                "asset.tag": {"label": "Tag", "phrase": "has a tag {operator}"},
                "asset.name": {
                    "label": "Name",
                    "phrase": "has a name {operator}",
                    "operators": {
                        "contains": "is called",
                        "matches": "is called exactly",
                    },
                },
                "asset.owner": {
                    "label": "Owner",
                    "phrase": "is owned by a name {operator}",
                    "operators": {
                        "contains": "is owned by",
                        "matches": "is owned by exactly",
                    },
                },
                "asset.manager": {
                    "label": "Manager",
                    "phrase": "is managed by a name {operator}",
                    "operators": {
                        "contains": "is managed by",
                        "matches": "is managed by exactly",
                    },
                },
                "asset.zone": {"label": "Zone", "phrase": "is zoned as"},
                "type.name": {"label": "Type", "phrase": "is of type"},
                "type.type.name": {"label": "Sub-type", "phrase": "is of sub-type"},
                "status": {"label": "Status", "phrase": "has a status of"},
                "segments.component": {
                    "label": "Component",
                    "phrase": "has a component of",
                },
            },
            "inspections": {
                "asset.name": {
                    "label": "Structure",
                    "phrase": "is for a structure with a name {operator}",
                    "operators": {"contains": "is for", "matches": "is for exactly"},
                },
                "inspector": {"label": "Inspected by", "phrase": "was inspected by"},
                "date": {"label": "Date", "phrase": "happened {operator}"},
                "type": {"label": "Type", "phrase": "is of type"},
                "comments": {
                    "label": "Comments",
                    "phrase": "has comments {operator}",
                    "operators": {"contains": "mentions"},
                },
                "segments.comments": {
                    "label": "Segment comments",
                    "phrase": "has segment comments {operator}",
                    "operators": {"contains": "has a segment that mentions"},
                },
                "segments.conditions": {
                    "label": "{label}",
                    "phrase": "has {article} {label} of",
                },
                "segments.scales": {
                    "label": "{label}",
                    "phrase": "has {article} {label} of",
                },
            },
            "works": {
                "asset.name": {
                    "label": "Structure",
                    "phrase": "is for a structure with a name {operator}",
                    "operators": {"contains": "is for", "matches": "is for exactly"},
                },
                "inspection.date": {
                    "label": "Inspection report date",
                    "phrase": "was raised from an inspection report that happened {operator}",
                },
                "planner": {"label": "Raised by", "phrase": "was raised by"},
                "date": {"label": "Date", "phrase": "was raised {operator}"},
                "status": {"label": "Status", "phrase": "has a status of"},
                "comments": {
                    "label": "Comments",
                    "phrase": "has comments {operator}",
                    "operators": {"contains": "mentions"},
                },
                "contractor.name": {
                    "label": "Contractor",
                    "phrase": "has been assigned to a contractor with a name {operator}",
                    "operators": {
                        "contains": "has been assigned to",
                        "matches": "has been assigned to exactly",
                    },
                },
                "contractor.contact": {
                    "label": "Contractor contact",
                    "phrase": "has contractor contact details {operator}",
                    "operators": {
                        "contains": "has the contractor contact details of",
                        "matches": "has the contractor contact details of exactly",
                    },
                },
                "stages.estimated.date": {
                    "label": "Estimated date",
                    "phrase": "was estimated {operator}",
                },
                "stages.estimated.cost": {
                    "label": "Estimated cost",
                    "phrase": "has an estimated cost {operator}",
                },
                "stages.estimated.handler": {
                    "label": "Estimated by",
                    "phrase": "was estimated by",
                },
                "stages.quoted.date": {
                    "label": "Quoted date",
                    "phrase": "was quoted {operator}",
                },
                "stages.quoted.cost": {
                    "label": "Quoted cost",
                    "phrase": "has a quoted cost {operator}",
                },
                "stages.quoted.handler": {
                    "label": "Quoted by",
                    "phrase": "was quoted by",
                },
                "stages.completed.date": {
                    "label": "Completed date",
                    "phrase": "was completed {operator}",
                },
                "stages.completed.cost": {
                    "label": "Completed cost",
                    "phrase": "has a completed cost {operator}",
                },
                "stages.completed.handler": {
                    "label": "Completed by",
                    "phrase": "was completed by",
                },
                "segments.assessed.conditions": {
                    "label": "Assessed {label}",
                    "phrase": "has an assessed {label} of",
                },
                "segments.assessed.scales": {
                    "label": "Assessed {label}",
                    "phrase": "has an assessed {label} of",
                },
                "segments.proposed.comments": {
                    "label": "Proposed segment comments",
                    "phrase": "has proposed segment comments {operator}",
                    "operators": {"contains": "proposes"},
                },
                "segments.proposed.conditions": {
                    "label": "Proposed {label}",
                    "phrase": "has a proposed {label} of",
                },
            },
        },
    }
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
            "type": field["type"],
            "values": {
                "source": dynamic["source"],
                "unwind": unwind,
                "match": {"$eq": [dynamic["key"], definition["key"]]},
                "key": dynamic["values"]["key"],
                "label": dynamic["values"]["label"],
            },
            "mapping": {
                "path": path,
                "key": definition["key"],
                "label": definition["label"],
            },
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
