import os

from pbshm import app as pbshm_app

from pbshm import ims
from keystone import layout


def create_app(test_config=None):
    # Create base PBSHM App
    app = pbshm_app.create_app(
        test_config=test_config, 
        layout_blueprint=layout.bp, 
        root_endpoint="layout.home"
    )

    # Overwrite base mappings
    app.config.from_mapping(
        LOGIN_MESSAGE="Project Keystone: Enter your authentication credentials.",
        FOOTER_MESSAGE="Project Keystone 2026 - a ROSEHIPS consortium project",
        NAVIGATION_MODE="icon",
        CONFIG_COLLECTION="ims_config",
        STRUCTURE_ASSET_COLLECTION="ims_asset",
        STRUCTURE_INSPECTION_COLLECTION="ims_inspection",
        STRUCTURE_WORKS_COLLECTION="ims_works",
        UPLOAD_FOLDER = os.path.join(app.instance_path, 'uploads')
    )

    # Ensure upload directory exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Add IMS Blueprints
    app.register_blueprint(ims.bp, url_prefix="/ims")  ## IMS

    # Return App
    return app
