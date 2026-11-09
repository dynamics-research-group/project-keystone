import math
import re
import unicodedata
from datetime import date
from typing import Any

from bson import json_util
from flask import Blueprint, Response, abort, jsonify, request

from pbshm.authentication import authenticate_request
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


# Search Settings
SEARCH_SETTINGS = {
    "max_selections": 20,
    "page_size": 50,
    "max_text_length": 200,
    "max_listed_options": 8,
    "default_subject": "structures",
    "default_fields": {
        "structures": "asset.name",
        "inspections": "asset.name",
        "works": "asset.name",
    },
}

# Search Results
SEARCH_RESULTS = {
    "structures": [
        "asset.name",
        "asset.owner",
        "asset.manager",
        "type.name",
        "type.type.name",
        "asset.zone",
        "status",
    ],
    "inspections": ["asset.name", "date", "inspector", "type"],
    "works": ["asset.name", "date", "inspection.date", "planner", "status"],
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
        "segments.comments": {"type": "string", "array": "segments"},
        "segments.conditions": {
            "type": "int",
            "array": "segments",
            "values": {"dynamic": "structure_types.conditions"},
        },
        "segments.scales": {
            "type": "int",
            "array": "segments",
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
            "array": "segments",
            "values": {"dynamic": "structure_types.conditions"},
        },
        "segments.assessed.scales": {
            "type": "int",
            "array": "segments",
            "values": {"dynamic": "structure_types.scales"},
        },
        "segments.proposed.comments": {"type": "string", "array": "segments"},
        "segments.proposed.conditions": {
            "type": "int",
            "array": "segments",
            "values": {"dynamic": "structure_types.conditions"},
        },
    },
}

# Search Operators
SEARCH_OPERATORS = {
    "string": {
        "python": str,
        "operators": ["contains", "starts_with", "ends_with", "matches"],
    },
    "date": {"python": str, "operators": ["on", "before", "after", "between"]},
    "int": {
        "python": int,
        "operators": ["equals", "less_than", "more_than", "between"],
    },
    "decimal": {
        "python": float,
        "operators": ["equals", "less_than", "more_than", "between"],
    },
}

# Search Text Patterns
SEARCH_TEXT_PATTERNS = {
    "contains": "_INPUT_",
    "starts_with": "^_INPUT_",
    "ends_with": "_INPUT_$",
    "matches": "^_INPUT_$",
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
        "articles": {"vowels": "aeiou", "vowel": "an", "consonant": "a"},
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
        "relationships": {
            "structures": {
                "inspections": "has an inspection report that",
                "works": "has a work order that",
            },
            "inspections": {
                "structures": "is for a structure that",
                "works": "has a work order that",
            },
            "works": {
                "structures": "is for a structure that",
                "inspections": "was raised from an inspection report that",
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


# Metadata Helper Methods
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
        } | ({"array": field["array"]} if "array" in field else {})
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


# Language Helper Methods
def _resolve_article_for_label(language: dict, template: str, label: str) -> str:
    """Resolve into the template the correct article for the label
    Used for dynamic metadata fields which have been loaded from the database
    and thus wont have had the correct phrases set in the search language

    Args:
        language (dict): language dictionary
        template (str): template to put the label and article in
        label (str): the label

    Returns:
        str: the resolved string
    """
    article = language["articles"]
    return template.replace(
        "{article}",
        (
            article["vowel"]
            if len(label) > 0 and label[0].lower() in article["vowels"]
            else article["consonant"]
        ),
    ).replace("{label}", label.lower())


def _generate_search_language(
    language_tag: str = "en-GB", metadata: dict = None
) -> dict:
    """Generate search language for the given IETF language tag and metadata fields

    Args:
        language_tag (str, optional): IETF language tag. Defaults to "en-GB".
        metadata (dict, optional): searchable metadata dictionary. Defaults to None.

    Returns:
        dict: language dictionary
    """
    # ensure parameters or set defaults
    language = (
        METADATA_LANGUAGE[language_tag]
        if language_tag in METADATA_LANGUAGE
        else METADATA_LANGUAGE["en-GB"]
    )
    if metadata is None:
        metadata = _generate_searchable_metadata()
    # only expose the language entries in metadata
    entities, fields = {}, {}
    for entity in metadata:
        # ensure entity exists in language for entities and fields
        if entity not in language["entities"] or entity not in language["fields"]:
            continue
        # build the language for the entity fields
        built_fields = {}
        for field_path in metadata[entity]:
            field = metadata[entity][field_path]
            # find the true source for dynamic fields
            label = field["mapping"]["label"] if "mapping" in field else ""
            source_path = field["mapping"]["path"] if "mapping" in field else field_path
            # ensure language exists for field
            if source_path not in language["fields"][entity]:
                continue
            source = language["fields"][entity][source_path]
            # fill in the dynamic phrases
            phrases = {}
            if "values" in field:
                phrases["in"] = _resolve_article_for_label(
                    language, source["phrase"], label
                )
            else:
                operators = language["operators"][field["type"]]
                overrides = source["operators"] if "operators" in source else {}
                for operator in operators:
                    phrases[operator] = _resolve_article_for_label(
                        language,
                        (
                            overrides[operator]
                            if operator in overrides
                            else source["phrase"]
                        ),
                        label,
                    ).replace("{operator}", operators[operator])
            # add field to builder
            built_fields[field_path] = {
                "label": source["label"].replace("{label}", label),
                "phrases": phrases,
            }
        # add entities and fields
        if len(built_fields) > 0:
            entities[entity] = language["entities"][entity]
            fields[entity] = built_fields
    # include only searchable relationships
    relationships = {}
    for subject in entities:
        if (
            subject not in ENTITY_RELATIONSHIPS
            or subject not in language["relationships"]
        ):
            continue
        relationships[subject] = {}
        phrases = language["relationships"][subject]
        for related in ENTITY_RELATIONSHIPS[subject]:
            if related in entities and related in phrases:
                relationships[subject][related] = phrases[related]
    # return compiled language dictionary
    return {
        "sentence": language["sentence"],
        "entities": entities,
        "relationships": relationships,
        "fields": fields,
    }


# Parse Query Document Helper Methods
def _abort_input(input: str, template: str) -> None:
    """Abort the request due to invalid input

    Args:
        input (str): the input value to truncate
        template (str): the message to set as the description
    """
    text = str(input)
    limit = SEARCH_SETTINGS["max_text_length"]
    abort(
        400,
        description=template.replace(
            "_INPUT_", f"'{text[:limit] if len(text) > limit else text}'"
        ),
    )


def _clean_text(text: str) -> str:
    """Clean input text

    Args:
        text (str): input text

    Returns:
        str: clean text
    """
    # abort any text greater than the limit
    if len(text) > SEARCH_SETTINGS["max_text_length"]:
        abort(
            400,
            description=f"search text cannot be longer than "
            f"{SEARCH_SETTINGS["max_text_length"]} characters",
        )
    # replace control characters with spaces and remove invisible characters
    cleaned = ""
    for character in text:
        category = unicodedata.category(character)
        if category == "Cc":
            cleaned += " "
        elif category != "Cf":
            cleaned += character
    # ensure cleaned text is not empty
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    if len(cleaned) == 0:
        abort(400, description="search text cannot be empty")
    # abort any request containing forbidden characters
    if re.search(r"[<>]|&#?\w+;", cleaned):
        _abort_input(cleaned, "_INPUT_ contains characters that are not allowed")
    # return cleaned text
    return cleaned


def _validate_input_value(field: dict, value: Any) -> Any:
    """Validate input value

    Args:
        field (dict): field dictionary
        value (Any): input value

    Returns:
        Any: cleaned input value
    """
    # ensure type of value is what is expected
    expected = SEARCH_OPERATORS[field["type"]]["python"]
    accepted = (int, float) if expected is float else (expected,)
    if isinstance(value, bool) or not isinstance(value, accepted):
        _abort_input(value, f"_INPUT_ is not a valid {field["type"]} value")
    # validate dropdowns
    if "values" in field:
        if value not in [option["key"] for option in field["values"]]:
            _abort_input(value, "_INPUT_ is not an available option")
        return value
    # validate dates
    if field["type"] == "date":
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            _abort_input(value, "_INPUT_ is not a valid date")
    # validate decimals
    max_float = (2**31) - 1
    if expected is float and (
        not (max_float * -1 < value < max_float) or not math.isfinite(value)
    ):
        _abort_input(value, "_INPUT_ is not a valid decimal value")
    # return clean text if string else return casted value
    return _clean_text(value) if expected is str else expected(value)


def _validate_query_selection(
    entity: str, selection: list, metadata: dict
) -> list[dict]:
    """Validate query selection

    Args:
        entity (str): searchable entity name
        selection (list): query selection objects
        metadata (dict): searchable metadata dictionary

    Returns:
        list[dict]: valid query selection objects
    """
    # ensure selection is a list
    if not isinstance(selection, list):
        abort(400, description=f"the selection for '{entity}' must be a list")
    # generate list of valid selections
    validated = []
    for clause in selection:
        # ensure clause contains only the correct keys
        if not isinstance(clause, dict) or sorted(clause) != [
            "field",
            "operator",
            "values",
        ]:
            abort(
                400,
                description=f"each selection for '{entity}' needs exactly a field, "
                "operator and values",
            )
        # ensure field is an accepted search field
        field_path = clause["field"]
        if not isinstance(field_path, str) or field_path not in metadata[entity]:
            _abort_input(
                field_path, f"_INPUT_ is not a valid field for entity '{entity}'"
            )
        field = metadata[entity][field_path]
        # ensure operator is accepted for the selected field
        operators = (
            ["in"]
            if "values" in field
            else SEARCH_OPERATORS[field["type"]]["operators"]
        )
        operator = clause["operator"]
        if not isinstance(operator, str) or operator not in operators:
            _abort_input(
                operator, f"_INPUT_ is not a valid operator for field '{field_path}'"
            )
        # ensure the number of values suits the operator
        values = clause["values"]
        if not isinstance(values, list):
            abort(
                400, description=f"the values for field '{field_path}' must be a list"
            )
        if not (
            0 < len(values) <= len(field["values"])
            if operator == "in"
            else len(values) == (2 if operator == "between" else 1)
        ):
            abort(
                400,
                description=f"the '{operator}' operator for field '{field_path}' "
                f"cannot have {len(values)} values",
            )
        # list of valid values
        validated_values = [_validate_input_value(field, value) for value in values]
        if operator == "between" and validated_values[0] > validated_values[1]:
            abort(
                400,
                description=f"the range for field '{field_path}' must go from the "
                "lower value to the higher value",
            )
        # append validated selection
        validated.append(
            {"field": field_path, "operator": operator, "values": validated_values}
        )
    return validated


def _validate_query(query: dict, metadata: dict = None) -> dict:
    """Validate query document

    Args:
        query (dict): query JSON object
        metadata (dict, optional): searchable metadata dictionary. Defaults to None.

    Returns:
        dict: valid query document
    """
    # ensure metadata dictionary
    if metadata is None:
        metadata = _generate_searchable_metadata()
    # ensure query contains only the correct keys
    if (
        not isinstance(query, dict)
        or "subject" not in query
        or "selection" not in query
        or not set(query.keys()).issubset(["page", "related", "selection", "subject"])
    ):
        abort(
            400,
            description="the search must be a JSON object containing at "
            "least subject and selection, but may also contain page and related",
        )
    # validate subject, page and related
    subject = query["subject"]
    if not isinstance(subject, str) or subject not in metadata:
        _abort_input(subject, "_INPUT_ is not a valid entity name")
    page = query["page"] if "page" in query else 0
    if isinstance(page, bool) or not isinstance(page, int) or page < 0:
        _abort_input(page, "_INPUT_ is not a valid page number")
    related = query["related"] if "related" in query else []
    if not isinstance(related, list):
        abort(400, description="the related entities must be a list")
    # do a forward check on total selection size
    selection = query["selection"]
    total = len(selection) if isinstance(selection, list) else 0
    for link in related:
        if isinstance(link, dict) and isinstance(
            link["selection"] if "selection" in link else None, list
        ):
            total += len(link["selection"])
    if total > SEARCH_SETTINGS["max_selections"]:
        abort(
            400,
            description=f"a search can have at most "
            f"{SEARCH_SETTINGS["max_selections"]} selections",
        )
    # validate selection
    validated_selection = _validate_query_selection(subject, selection, metadata)
    # validate related objects
    relationships = (
        ENTITY_RELATIONSHIPS[subject] if subject in ENTITY_RELATIONSHIPS else {}
    )
    validated_related = []
    for link in related:
        # validate link contains on the required keys
        if not isinstance(link, dict) or sorted(link) != ["entity", "selection"]:
            abort(
                400,
                description="each related entity needs exactly an entity and selection",
            )
        # validate entity exists as a searchable entity and is a valid link to subject
        entity = link["entity"]
        if (
            not isinstance(entity, str)
            or entity not in metadata
            or entity not in relationships
        ):
            _abort_input(
                entity, f"_INPUT_ is not a valid related entity for '{subject}'"
            )
        # ensure only one entry per entity
        if entity in [existing["entity"] for existing in validated_related]:
            abort(400, description=f"'{entity}' can only be related once")
        # validate links selections
        link_selection = _validate_query_selection(entity, link["selection"], metadata)
        if len(link_selection) == 0:
            abort(
                400,
                description=f"the related entity '{entity}' needs at least a selection",
            )
        validated_related.append({"entity": entity, "selection": link_selection})
    # an empty search is only rejected once everything else is known to be valid
    if total == 0:
        abort(400, description="a search needs at least one selection")
    # return validated query dictionary
    return {
        "subject": subject,
        "selection": validated_selection,
        "related": validated_related,
        "page": page,
    }


# Query Builder Helper Methods
def _build_condition(field: dict, operator: str, values: list) -> dict:
    """Build the condition part of the associated selection's predicate
    e.g it builds the " = 'world'" not the full "field = 'world'"

    Args:
        field (dict): searchable field definition
        operator (str): query operator
        values (list): query value

    Returns:
        dict: condition dictionary
    """
    # array matching for lists
    if operator == "in":
        return {"$in": values}
    # regex match to ignore case and escape value for literal matches
    if field["type"] == "string":
        return {
            "$regex": SEARCH_TEXT_PATTERNS[operator].replace(
                "_INPUT_", re.escape(values[0])
            ),
            "$options": "i",
        }
    # ranges for dates and numbers
    if operator == "between":
        return {"$gte": values[0], "$lte": values[1]}
    if operator in ["less_than", "before"]:
        # filter out empty dates stored as ""
        return {"$lt": values[0]} | ({"$gt": ""} if field["type"] == "date" else {})
    if operator in ["more_than", "after"]:
        return {"$gt": values[0]}
    return {"$eq": values[0]}


def _build_expression(entity: str, selection: list, metadata: dict) -> dict:
    """Build the expressions of the predicate
    e.g it builds the "field1 = 'world' AND field2 = 'hello'"

    Args:
        entity (str): entity name
        selection (list): list of query selection objects
        metadata (dict): searchable metadata dictionary

    Returns:
        dict: expression operator with list of expressions
    """
    conditions, arrays = [], {}
    for clause in selection:
        field = metadata[entity][clause["field"]]
        condition = _build_condition(field, clause["operator"], clause["values"])
        # wrap condition in an element match for mapped (dynamic) fields
        path = clause["field"]
        if "mapping" in field:
            path = field["mapping"]["path"]
            condition = {
                "$elemMatch": {"key": field["mapping"]["key"], "value": condition}
            }
        # group clauses on the same array together so they match on the same element index
        if "array" in field:
            if field["array"] not in arrays:
                arrays[field["array"]] = []
            arrays[field["array"]].append({path[len(field["array"]) + 1 :]: condition})
        else:
            conditions.append({path: condition})
    # append grouped clauses to conditions
    for array in arrays:
        conditions.append({array: {"$elemMatch": {"$and": arrays[array]}}})
    return {"$and": conditions} if len(conditions) > 0 else {}


def _build_related_lookup(
    subject: str, entity: str, selection: list, metadata: dict
) -> list[dict]:
    """Build lookup to related entity from the subject
    e.g "JOIN entity ON subject.field_name = entity.field_name"

    Args:
        subject (str): subject entity
        entity (str): related entity
        selection (list): list of selection objects
        metadata (dict): searchable metadata dictionary

    Returns:
        list[dict]: lookup dictionary
    """
    collection, aggregates = ENTITY_COLLECTION[entity]
    variables, joins = {}, []
    for link in ENTITY_RELATIONSHIPS[subject][entity]:
        variable = f"link_{len(joins)}"
        variables[variable] = f"${link["source"]}"
        joins.append({"$eq": [f"${link["target"]}", f"$${variable}"]})
    alias = f"_related_{entity}"
    return [
        {
            "$lookup": {
                "from": collection().name,
                "let": variables,
                "pipeline": aggregates
                + [
                    {"$match": {"$expr": {"$and": joins}}},
                    {"$match": _build_expression(entity, selection, metadata)},
                    {"$limit": 1},
                    {"$project": {"_id": 1}},
                ],
                "as": alias,
            }
        },
        {"$match": {f"{alias}.0": {"$exists": True}}},
        {"$unset": alias},
    ]


def _build_aggregation_pipeline(query: dict, metadata: dict) -> list[dict]:
    """Build aggregate pipeline for query

    Args:
        query (dict): query JSON object
        metadata (dict): searchable metadata dictionary

    Returns:
        list[dict]: aggregate pipeline
    """
    aggregates = ENTITY_COLLECTION[query["subject"]][1]
    selection = _build_expression(query["subject"], query["selection"], metadata)
    pipeline = aggregates + ([{"$match": selection}] if len(selection) > 0 else [])
    for link in query["related"]:
        pipeline += _build_related_lookup(
            query["subject"], link["entity"], link["selection"], metadata
        )
    page_size = SEARCH_SETTINGS["page_size"]
    return pipeline + [
        {"$sort": {"_id": 1}},
        {
            "$facet": {
                "results": [
                    {"$skip": query["page"] * page_size},
                    {"$limit": page_size},
                ],
                "total": [{"$count": "count"}],
            }
        },
    ]


# Flask Variables
@search_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["searchable_metadata"] = _generate_searchable_metadata
    state.app.jinja_env.globals["search_language"] = _generate_search_language
    state.app.jinja_env.globals["search_settings"] = dict(SEARCH_SETTINGS)
    state.app.jinja_env.globals["search_results"] = dict(SEARCH_RESULTS)


# Error handlers
@search_bp.errorhandler(400)
def handle_bad_request(error):
    return jsonify({"error": error.description}), 400


# Routes
@search_bp.route("/query", methods=["POST"])
@authenticate_request("ims-search-query")
def query():
    # ensure POST request
    if request.method != "POST":
        abort(400, description="the search must be sent as a POST")
    # ensure json request
    if not request.is_json:
        abort(400, description="the search must be sent as JSON")
    # validate query
    metadata = _generate_searchable_metadata()
    valid_query = _validate_query(request.get_json(silent=True), metadata)
    # run query
    collection = ENTITY_COLLECTION[valid_query["subject"]][0]
    data = []
    for document in collection().aggregate(
        _build_aggregation_pipeline(valid_query, metadata)
    ):
        data.append(document)
    # return paginated results
    total = data[0]["total"][0]["count"] if len(data[0]["total"]) > 0 else 0
    return Response(
        json_util.dumps(
            {
                "subject": valid_query["subject"],
                "results": data[0]["results"],
                "page": valid_query["page"],
                "total": {
                    "pages": math.ceil(total / SEARCH_SETTINGS["page_size"]),
                    "records": total,
                },
            }
        ),
        mimetype="application/json",
    )
