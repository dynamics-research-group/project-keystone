import os
import json

from flask import Flask
from werkzeug.exceptions import Unauthorized

from pbshm import (
    authentication,
    initialisation,
    mechanic,
    timekeeper,
    ims
)
from keystone import layout

def create_app(test_config=None):
    # Create Flask App
    app = Flask(__name__, instance_relative_config=True)

    # Load Configuration
    app.config.from_mapping(
        LOGIN_MESSAGE="Project Keystone: Enter your authentication credentials.",
        FOOTER_MESSAGE="Project Keystone 2026 - a ROSEHIPS consortium project",
        NAVIGATION_MODE="icon",
        CONFIG_COLLECTION="ims_config",
        STRUCTURE_ASSET_COLLECTION="ims_asset",
        STRUCTURE_INSPECTION_COLLECTION="ims_inspection",
        STRUCTURE_WORKS_COLLECTION="ims_works",
        TESTING=False,
    )
    (
        app.config.from_file("config.json", load=json.load, silent=True)
        if test_config is None
        else app.config.from_mapping(test_config)
    )

    # Ensure Instance Folder
    try:
        os.makedirs(app.instance_path)
    except OSError:
        pass

    # Add Core Blueprints
    app.register_blueprint(initialisation.bp)  ## Initialisation
    app.register_blueprint(mechanic.bp)  ## Mechanic
    app.register_blueprint(timekeeper.bp, url_prefix="/timekeeper")  ## Timekeeper
    app.register_blueprint(authentication.bp, url_prefix="/authentication")  ## Authentication

    # Add Keystone Blueprints
    app.register_blueprint(layout.bp, url_prefix="/layout")  ## Layout

    # Add IMS Blueprints
    app.register_blueprint(ims.bp, url_prefix="/ims") ## IMS

    # Set Root Page
    app.add_url_rule("/", endpoint="layout.home")

    # Register Error Handlers
    app.register_error_handler(Unauthorized, authentication.handle_unauthorised_request)

    # Return App
    return app
