from bson import ObjectId
from pymongo.command_cursor import CommandCursor
from flask import Blueprint, render_template, request, redirect, url_for, abort
from urllib.request import urlopen
import json


from pbshm.authentication import authenticate_request
from pbshm.db import user_collection

import pbshm.mechanic.mechanic as mechanic

from pbshm.ims.db import (
    structure_asset_collection,
)

from pbshm.ims.structures import (
    structure_bp,
)

# Create Inspection Blueprint
asset_readiness_level_bp = Blueprint(
    "asset_readiness_level",
    __name__,
    url_prefix="/asset_readiness_level",
    template_folder="templates",
)

# ---------------------------------------------------------------------------
# Widget functions
# --------------------------------------------------------------------------


@asset_readiness_level_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["arl_counts_data"] = _arl_counts


def _arl_counts(data: list = None) -> dict:
    """
        Gets the counts of structures for each Asset Readiness Level (ARL) from the provided data.
        If no data is provided, it retrieves the counts from the database.
    """

    arl_counts = [0, 0, 0, 0, 0]
    arl_unassessed = 0

    if data is not None:
        for structure in data:
            level = structure.get("asset_readiness_level")
            if level in (0, 1, 2, 3, 4):
                arl_counts[level] += 1
            else:
                arl_unassessed += 1
    else:
        pipeline = [
            {"$match": {"asset_readiness_level": {"$in": [0, 1, 2, 3, 4]}}},
            {"$group": {"_id": "$asset_readiness_level", "count": {"$sum": 1}}},
            {"$sort": {"_id": 1}},
        ]

        counts = list(structure_asset_collection().aggregate(pipeline))

        for count in counts:
            arl_counts[count["_id"]] = count["count"]

    return {
        "arl_counts": arl_counts,
        "arl_unassessed": arl_unassessed,
    }


def get_pbshm_schema(version="latest"):
    # Retrieve Asset List
    print("Retrieving list of assets for {version}".format(version=version))
    download_url = ""
    with urlopen(
        mechanic.GITHUB_RELEASE_LATEST.format(
            owner=mechanic.REPO_OWNER, repo=mechanic.REPO_NAME
        )
        if version == "latest"
        else mechanic.GITHUB_RELEASE_TAG.format(
            owner=mechanic.REPO_OWNER, repo=mechanic.REPO_NAME, tag=version
        )
    ) as response:
        if response.getcode() != 200:
            print(
                "An error occured while trying to retrieve the assets for version: {version} of the PBSHM Schema".format(
                    version=version
                )
            )
        else:
            raw = response.read()
            data = json.loads(raw.decode("utf-8"))
            # Find the correct Asset
            for asset in data["assets"]:
                if asset["name"] == mechanic.REPO_RELEASE_FILE:
                    download_url = asset["browser_download_url"]
                    break
    # Ensure Download URL
    if download_url == "":
        print(
            "Sorry, we were unable to find the correct asset for version: {version}".format(
                version=version
            )
        )
        return
    # Download Schema
    print(
        "Downloading {version} schema from {url}".format(
            version=version, url=download_url
        )
    )
    with urlopen(download_url) as response:
        if response.getcode() != 200:
            print(
                "An error occured while trying to download the PBSHM Schema version: {version}".format(
                    version=version
                )
            )
        else:
            raw = response.read()
            schema = json.loads(raw.decode("utf-8"))
            # print("Installing {version} into {collection}".format(version=version, collection=collection))
            return schema


def _assess():
    # Get the PBSHM Schema
    schema = get_pbshm_schema()
    if not schema:
        abort(500, description="Unable to retrieve PBSHM Schema for ARL assessment.")

    print("Retrieved PBSHM Schema for ARL assessment.")

    collection = structure_asset_collection()

    # --------------------------------------------------------------
    # Single aggregation that writes back to the collection:
    #   Step 1: Documents that match the schema → ARL = 1 - 4
    #   Step 2: Documents that do NOT match the schema → ARL = 0
    #   Step 3: $merge writes the assessed documents back by _id
    # --------------------------------------------------------------
    collection.aggregate(
        [
            {"$match": {"$jsonSchema": schema}},
            {
                "$set": {
                    "asset_readiness_level": {
                        "$switch": {
                            "branches": [
                                # features present (health == 1)- 4 (highest priority)
                                {
                                    "case": {
                                        "$and": [
                                            {
                                                "$ne": [
                                                    {"$type": "$features"},
                                                    "missing",
                                                ]
                                            },
                                            {"$eq": ["$health.state", 1]},
                                        ]
                                    },
                                    "then": 4,
                                },
                                # features present (health not 1)- 3
                                {
                                    "case": {
                                        "$ne": [{"$type": "$features"}, "missing"]
                                    },
                                    "then": 3,
                                },
                                # channels present - 2
                                {
                                    "case": {
                                        "$ne": [{"$type": "$channels"}, "missing"]
                                    },
                                    "then": 2,
                                },
                                # models present - 1
                                {
                                    "case": {"$ne": [{"$type": "$models"}, "missing"]},
                                    "then": 1,
                                },
                            ],
                            # matches schema but has none of the three
                            "default": 0,
                        }
                    }
                }
            },
            {
                "$unionWith": {
                    "coll": collection.name,
                    "pipeline": [
                        {"$match": {"$nor": [{"$jsonSchema": schema}]}},
                        {"$set": {"asset_readiness_level": 0}},
                    ],
                }
            },
            {
                "$merge": {
                    "into": collection.name,
                    "on": "_id",
                    "whenMatched": "merge",
                    "whenNotMatched": "discard",
                }
            },
        ]
    )


# ---------------------------------------------------------------------------
# Asset Readiness Level (ARL) Assessment
# --------------------------------------------------------------------------


@asset_readiness_level_bp.route("/assess", defaults={"id": None}, methods=["GET"])
@asset_readiness_level_bp.route("/<id>/assess", methods=["GET"])
@authenticate_request("ims-asset_readiness-level")
def assess(id):

    _assess()

    # redirect to the structures catalogue page after assessment
    return redirect(url_for(f"ims.{structure_bp.name}.catalogue", structure_type_id=id))
