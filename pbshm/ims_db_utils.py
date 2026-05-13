from flask import current_app, g
from pbshm.db import db_connect


def config_collection():
    """
    Returns the config collection from the database

    Return:
        mongoDB collection: The config collection
    """
    if "config_collection" not in g:
        g.config_collection = db_connect()[current_app.config["CONFIG_COLLECTION"]]
    return g.config_collection


def structure_asset_collection():
    """
    Returns the assets collection from the database

    Return:
        mongoDB collection: The assets collection
    """
    if "structure_asset_collection" not in g:
        g.structure_asset_collection = db_connect()[
            current_app.config["STRUCTURE_ASSET_COLLECTION"]
        ]
    return g.structure_asset_collection


def structure_inspection_collection():
    """
    Returns the inspections collection from the database

    Return:
        mongoDB collection: The inspections collection
    """
    if "structure_inspection_collection" not in g:
        g.structure_inspection_collection = db_connect()[
            current_app.config["STRUCTURE_INSPECTION_COLLECTION"]
        ]
    return g.structure_inspection_collection


def structure_works_collection():
    """
    Returns the inspections collection from the database

    Return:
        mongoDB collection: The inspections collection
    """
    if "structure_works_collection" not in g:
        g.structure_works_collection = db_connect()[
            current_app.config["STRUCTURE_WORKS_COLLECTION"]
        ]
    return g.structure_works_collection
