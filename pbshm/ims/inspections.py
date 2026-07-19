from flask import Blueprint, render_template

from pbshm.authentication import authenticate_request

from pbshm.ims.db import structure_inspection_collection

# Create Inspection Blueprint
inspection_bp = Blueprint(
    "inspections", __name__, url_prefix="/inspections", template_folder="templates"
)


@inspection_bp.route("/catalogue")
@authenticate_request("ims-inspections-catalogue")
def catalogue():

    data = []
    for inspection in structure_inspection_collection().aggregate(
        [
            {
                "$project": {
                    "_id": 0,
                    "id": "$_id",
                    "asset.name": 1,
                    "date": 1,
                    "inspector": 1,
                    "type": 1,
                }
            },
            {"$sort": {"date": 1}},
        ]
    ):
        data.append(inspection)

    return render_template(f"{inspection_bp.name}/catalogue.html", data=data)
