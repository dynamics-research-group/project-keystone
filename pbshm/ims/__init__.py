from flask import Blueprint

from pbshm.ims.structures import *
from pbshm.ims.structure_types import *
from pbshm.ims.inspections import *
from pbshm.ims.asset_readiness_level import *
from pbshm.ims.pending_inspections import *
from pbshm.ims.dashboard import *
from pbshm.ims.statistics import *
from pbshm.ims.structure_condition_index import *

# Create the IMS Blueprint
bp = Blueprint("ims", __name__, template_folder="templates")

bp.register_blueprint(structure_type_bp)
bp.register_blueprint(structure_bp)
bp.register_blueprint(inspection_bp)
bp.register_blueprint(asset_readiness_level_bp)
bp.register_blueprint(pending_inspections_bp)
bp.register_blueprint(dashboard_bp)
bp.register_blueprint(statistics_bp)
bp.register_blueprint(structure_condition_index_bp)
