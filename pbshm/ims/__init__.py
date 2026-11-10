from flask import Blueprint

from pbshm.ims.search import *
from pbshm.ims.structures import *
from pbshm.ims.structure_types import *
from pbshm.ims.inspections import *
from pbshm.ims.works import *

# Create the IMS Blueprint
bp = Blueprint("ims", __name__, template_folder="templates")

bp.register_blueprint(search_bp)
bp.register_blueprint(structure_type_bp)
bp.register_blueprint(structure_bp)
bp.register_blueprint(inspection_bp)
bp.register_blueprint(work_bp)