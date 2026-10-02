from bson import ObjectId
from pymongo.command_cursor import CommandCursor
from flask import Blueprint, render_template, request, redirect, url_for, abort
from urllib.request import urlopen
import json


from pbshm.authentication import authenticate_request


from pbshm.ims.db import (
    structure_asset_collection,
    structure_inspection_collection,
)

from pbshm.ims.dashboard import (
    dashboard_bp,
)

from pbshm.ims.structures import (
    _load_structure_or_404,
    _load_structure_type_for,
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
    state.app.jinja_env.globals["structure_condition_index"] = (
        _structure_condition_index
    )


def _structure_condition_index() -> list:
    """
    Gets the Structure Condition Index (SCI) assessment data.
    """
    # create a histogram of the BCI values for all structures
    pipeline = [
        # 1. Match documents where "structure_condition_index" exists and is a number
        {
            "$match": {
                "structure_condition_index": {
                    "$type": "number"
                }  # matches int, long, double, decimal
            }
        },
        # 2. Bucket into a histogram
        {
            "$bucket": {
                "groupBy": "$structure_condition_index",
                "boundaries": [
                    0,
                    40,
                    65,
                    80,
                    90,
                    120,
                ],  # must be sorted, equal-ish spacing
                "default": "Other",  # values outside boundaries
                "output": {
                    "count": {"$sum": 1},
                    "avg": {"$avg": "$structure_condition_index"},
                    "min": {"$min": "$structure_condition_index"},
                    "max": {"$max": "$structure_condition_index"},
                },
            }
        },
        {"$sort": {"_id": 1}},
    ]

    result = list(structure_asset_collection().aggregate(pipeline))

    # labels = [str(r["_id"]) for r in result]
    labels = [
        "0-40 [very poor]",
        "40-65 [poor]",
        "65-80 [fair]",
        "80-90 [good]",
        "90-120 [very good]",
    ]
    counts = [r["count"] for r in result]

    histogram = {
        "labels": labels,
        "counts": counts,
        "pairs": list(zip(labels, counts)),
    }

    return histogram


def _assess(structure_id: str = None) -> None:
    """
    Performs the Structure Condition Index (SCI) assessment.
    """
    structure = None
    if structure_id is not None:
        structure = _load_structure_or_404(id=structure_id)

    # Perform the SCI assessment either on single structure or on all structures
    structures = (
        [structure]
        if structure is not None
        else list(structure_asset_collection().find({}))
    )

    for current_structure in structures:

        # print(f"Assessing Structure: {current_structure['asset']['name']}")
        bridge_condition_index = _calculate_bci(current_structure)

        if bridge_condition_index is not None:
            # update datebase with the calculated BCI
            structure_asset_collection().update_one(
                {"_id": current_structure["_id"]},
                {"$set": {"structure_condition_index": bridge_condition_index}},
            )


def _calculate_bci(structure: dict) -> float:
    """
    Calculates the Structure Condition Index (SCI) for a given structure.
    """
    # find last inspection for the structure
    current_structure_name = structure["asset"]["name"]

    lattest_inspection = next(
        structure_inspection_collection().aggregate(
            [
                {
                    "$match": {
                        "asset.name": current_structure_name,
                        # "type": inspection_type["name"],
                    }
                },
                {
                    "$project": {
                        "_id": 1,
                        "segments": 1,
                        "date": 1,  # needed for sorting
                    },
                },
                {"$sort": {"date": -1}},
                {"$limit": 1},
            ]
        ),
        None,
    )

    if lattest_inspection is None:
        return None  # No inspections found for this structure, skip to the next one

    structure_type = _load_structure_type_for(structure)

    # ============================================================================
    # temporary hard coding of Bridge Condition Index

    # extent and severity look-up table
    element_condition_score_lookup = {
        # A
        (1, 1): 1.0,
        # B
        (2, 1): 1.0,
        (2, 2): 2.0,
        (2, 3): 3.0,
        (2, 4): 4.0,
        (2, 5): 5.0,
        # C
        (3, 1): 1.1,
        (3, 2): 2.1,
        (3, 3): 3.2,
        (3, 4): 4.1,
        (3, 5): 5.0,
        # D
        (4, 1): 1.3,
        (4, 2): 2.3,
        (4, 3): 3.3,
        (4, 4): 4.3,
        (4, 5): 5.0,
        # E
        (5, 1): 1.7,
        (5, 2): 2.7,
        (5, 3): 3.7,
        (5, 4): 4.7,
        (5, 5): 5.0,
    }

    bcs_sum_numerator = 0.0
    bcs_sum_denominator = 0.0

    for segment in lattest_inspection.get("segments", []):

        # --------------------------------------------------------------
        # Step 1: Element Condition Score (ECS) Assessment
        # --------------------------------------------------------------

        extent = next(
            (
                item["value"]
                for item in segment["conditions"]
                if item["key"] == "extent"
            ),
            None,
        )
        severity = next(
            (
                item["value"]
                for item in segment["conditions"]
                if item["key"] == "severity"
            ),
            None,
        )

        element_condition_score = element_condition_score_lookup[(extent, severity)]

        # --------------------------------------------------------------
        # Step 2: Element Importance Factor (EIF) Assessment
        # --------------------------------------------------------------

        element_importance_factor = next(
            (
                item["value"]
                for item in segment["scales"]
                if item["key"] == "importancefactor"
            ),
            None,
        )

        # --------------------------------------------------------------
        # Step 3: Element Condition Factor (ECF) Assessment
        # --------------------------------------------------------------

        element_condition_factor = 0.0  # very high
        if element_importance_factor is not None:
            if element_importance_factor == 1:  # low importance
                element_condition_factor = 1.2 - (
                    (element_condition_score - 1.0) * (1.2 / 4.0)
                )
            elif element_importance_factor == 1.2:  # medium importance
                element_condition_factor = 0.6 - (
                    (element_condition_score - 1.0) * (0.6 / 4.0)
                )
            elif element_importance_factor == 1.5:  # high importance
                element_condition_factor = 0.3 - (
                    (element_condition_score - 1.0) * (0.3 / 4.0)
                )
            elif element_importance_factor == 2.0:  # very high importance
                element_condition_factor = 0.0

        # --------------------------------------------------------------
        # Step 4: Element Condition Index (ECI) Assessment
        # --------------------------------------------------------------

        element_condition_index = element_condition_score - element_condition_factor

        # --------------------------------------------------------------
        # Step 5: Overal Bridge Condition Score (BCS) Assessment
        # --------------------------------------------------------------

        bcs_sum_numerator += element_condition_index * element_importance_factor
        bcs_sum_denominator += element_importance_factor

    # Overall Bridge Condition Score (BCS) Assessment
    if bcs_sum_denominator > 0:
        bridge_condition_score = bcs_sum_numerator / bcs_sum_denominator
    else:
        bridge_condition_score = 0.0

    # --------------------------------------------------------------
    # Step 6: Bridge Condition Index (BCI) Assessment
    # --------------------------------------------------------------

    bridge_condition_index = 100.0 - (
        2 * ((bridge_condition_score**2) + (6.5 * bridge_condition_score) - 7.5)
    )

    # ============================================================================
    return bridge_condition_index


# ---------------------------------------------------------------------------
# Structure Condition Index (SCI) Assessment
# --------------------------------------------------------------------------


@structure_condition_index_bp.route("/assess", defaults={"id": None}, methods=["GET"])
@structure_condition_index_bp.route("/<id>/assess", methods=["GET"])
@authenticate_request("ims-structure_condition_index-assess")
def assess(id):

    _assess()

    # redirect to the structures catalogue page after assessment
    return redirect(url_for(f"ims.{dashboard_bp.name}.dashboard"))
