from flask import Blueprint
from pbshm.layout.layout import bp as base_bp, home as base_home, diagnostics as base_diagnostics
from pbshm.authentication import authenticate_request

bp = Blueprint("layout", __name__, static_folder="static", template_folder="templates")
bp.register_blueprint(base_bp)


@bp.route("/home")
@authenticate_request("layout-home")
def home():
    return base_home()

@bp.route("/diagnostics")
@authenticate_request("layout-diagnostics")
def diagnostics():
    return base_diagnostics()
