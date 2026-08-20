from flask import Blueprint

from pbshm.ims.structures import *
from pbshm.ims.structure_types import *
from pbshm.ims.search import *

# Create the IMS Blueprint
bp = Blueprint("ims", __name__, template_folder="templates")

bp.register_blueprint(structure_type_bp)
bp.register_blueprint(structure_bp)
bp.register_blueprint(search_bp)
