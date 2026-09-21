from flask import current_app as app, g
from pymongo.collection import Collection

from pbshm.db import db_connect


def config_collection() -> Collection:
    """Configs Collection

    Returns:
        Collection: config collection
    """
    if "config_collection" not in g:
        g.config_collection = db_connect()[app.config["IMS_CONFIG_COLLECTION"]]
    return g.config_collection


def structure_collection() -> Collection:
    """Structures Collection

    Returns:
        Collection: structure collection
    """
    if "structure_collection" not in g:
        g.structure_collection = db_connect()[app.config["IMS_STRUCTURE_COLLECTION"]]
    return g.structure_collection


def inspection_collection() -> Collection:
    """Inspection Reports Collection

    Returns:
        Collection: inspection collection
    """
    if "inspection_collection" not in g:
        g.inspection_collection = db_connect()[app.config["IMS_INSPECTION_COLLECTION"]]
    return g.inspection_collection


def work_collection() -> Collection:
    """Work Orders Collection

    Returns:
        Collection: work collection
    """
    if "work_collection" not in g:
        g.work_collection = db_connect()[app.config["IMS_WORK_COLLECTION"]]
    return g.work_collection
