import pymongo
from flask import current_app, g
from pbshm.db import db_connect

#config
def config_collection():
    if "config_collection" not in g:
        g.config_collection = db_connect()[current_app.config["CONFIG_COLLECTION"]]
    return g.config_collection

#config
def structure_asset_collection():
    if "structure_asset_collection" not in g:
        g.structure_asset_collection = db_connect()[current_app.config["STRUCTURE_ASSET_COLLECTION"]]
    return g.structure_asset_collection

#config
def structure_inspection_collection():
    if "structure_inspection_collection" not in g:
        g.structure_inspection_collection = db_connect()[current_app.config["STRUCTURE_INSPECTION_COLLECTION"]]
    return g.structure_inspection_collection

#structure works
def structure_works_collection():
    if "structure_works_collection" not in g:
        g.structure_works_collection = db_connect()[current_app.config["STRUCTURE_WORKS_COLLECTION"]]
    return g.structure_works_collection
