from flask import Blueprint


from pbshm.ims.dashboard.asset_readiness_level import *
from pbshm.ims.dashboard.pending_inspections import *
from pbshm.ims.dashboard.dashboard import *
from pbshm.ims.dashboard.statistics import *
from pbshm.ims.dashboard.structure_condition_index import *

# Create the IMS Blueprint
bp = Blueprint("dashboard", __name__, template_folder="templates")


bp.register_blueprint(asset_readiness_level_bp)
bp.register_blueprint(pending_inspections_bp)
bp.register_blueprint(dashboard_bp)
bp.register_blueprint(statistics_bp)
bp.register_blueprint(structure_condition_index_bp)
