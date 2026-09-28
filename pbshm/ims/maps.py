from bson import ObjectId, json_util
from flask import Blueprint, render_template, abort

from pbshm.authentication import authenticate_request

from pbshm.ims.db import config_collection, structure_collection

# Create Map Blueprint
map_bp = Blueprint("maps", __name__, url_prefix="/maps", template_folder="templates")


# Helper Methods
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


def _catalogue_data(structure_type: None) -> list[dict]:
    data = []
    for structure in structure_collection().aggregate(
        [
            {
                "$match": (
                    {
                        "type.name": (
                            structure_type if structure_type else {"$exists": True}
                        )
                    }
                    | {
                        "metadata.Latitude": {"$exists": True, "$nin": [None, ""]},
                        "metadata.Longitude": {"$exists": True, "$nin": [None, ""]},
                    }
                )
            },
            {
                "$project": {
                    "_id": 0,
                    "id": "$_id",
                    "asset": 1,
                    "type": 1,
                    "status": 1,
                    "metadata.Latitude": 1,
                    "metadata.Longitude": 1,
                    "files.featured.image": 1,
                }
            },
        ]
    ):
        data.append(structure)
    return data


# filter methods
def _bson_to_json(data) -> str:
    return json_util.dumps(data)


@map_bp.record_once
def register_functions(state):
    state.app.jinja_env.filters["bsontojson"] = _bson_to_json


# Routes
@map_bp.route("/<structure_type_id>")
@map_bp.route("/", defaults={"structure_type_id": None})
@authenticate_request("ims-structures-catalogue")
def catalogue(structure_type_id):
    structure_type = (
        _load_structure_type_or_404(structure_type_id) if structure_type_id else None
    )
    return render_template(
        f"{map_bp.name}/catalogue.html",
        structure_type=structure_type,
        data=_catalogue_data(structure_type["name"] if structure_type else None),
    )
