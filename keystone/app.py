import os
import getpass
from pathlib import Path
from flask import current_app
import click
from flask.cli import with_appcontext

from pbshm import app as pbshm_app

from pbshm import ims
from keystone import layout

@click.command("set-api-key")
@click.argument("key", required=False)
@with_appcontext
def set_api_key(key):
    """Set the API key in the instance file."""
    if key is None:
        key = getpass.getpass("Enter API key: ")

    file_path = Path(current_app.instance_path) / "api_key.txt"
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, "w") as f:
        f.write(key.strip())
    os.chmod(file_path, 0o600)
    click.echo(f"API key saved to {file_path}")


def get_api_key_from_instance(filename="api_key.txt", app=None):
    """
    Load an API key from a file inside the Flask instance folder.
    If the file does not exist or is empty, prompt the user interactively,
    save the key, and return it.
    """
    if app is None:
        # Use current_app if available, otherwise raise
        try:
            app = current_app._get_current_object()
        except RuntimeError:
            raise RuntimeError("No Flask application context. Pass 'app' explicitly.")

    # Build the full path inside the instance folder
    file_path = Path(app.instance_path) / filename

    # 1. Try to read existing key
    if file_path.exists() and file_path.is_file():
        try:
            with open(file_path, "r") as f:
                key = f.read().strip()
            if key:
                return key
            else:
                print(f"Warning: {file_path} is empty.")
        except (IOError, OSError) as e:
            print(f"Error reading {file_path}: {e}")

    # 2. File missing or empty – prompt user
    print(f"API key file '{filename}' not found or invalid in instance folder.")
    key = getpass.getpass("Please enter your API key: ").strip()
    if not key:
        raise ValueError("API key cannot be empty.")

    # 3. Ensure instance folder exists
    file_path.parent.mkdir(parents=True, exist_ok=True)

    # 4. Save key to file
    try:
        with open(file_path, "w") as f:
            f.write(key)
        # Optional: set restrictive permissions (Unix only)
        os.chmod(file_path, 0o600)
        print(f"API key saved to {file_path}")
    except (IOError, OSError) as e:
        print(f"Error saving API key: {e}")

    return key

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
        GOOGLEMAPS_KEY=get_api_key_from_instance(app=app)
    )

    # Add IMS Blueprints
    app.register_blueprint(ims.bp, url_prefix="/ims")  ## IMS

    # Return App
    return app

