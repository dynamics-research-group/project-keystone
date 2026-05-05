import pymongo
from flask import current_app, g
from bson import ObjectId

from pbshm.db import db_connect

#config
def config_collection():
    if "config_collection" not in g:
        g.config_collection = db_connect()[current_app.config["CONFIG_COLLECTION"]]
    return g.config_collection

#assets
def structure_asset_collection():
    if "structure_asset_collection" not in g:
        g.structure_asset_collection = db_connect()[current_app.config["STRUCTURE_ASSET_COLLECTION"]]
    return g.structure_asset_collection

#inspections
def structure_inspection_collection():
    if "structure_inspection_collection" not in g:
        g.structure_inspection_collection = db_connect()[current_app.config["STRUCTURE_INSPECTION_COLLECTION"]]
    return g.structure_inspection_collection

#structure works
def structure_works_collection():
    if "structure_works_collection" not in g:
        g.structure_works_collection = db_connect()[current_app.config["STRUCTURE_WORKS_COLLECTION"]]
    return g.structure_works_collection


#--------------------------------------------------------------------------------------------------------------
def get_structure_type_jsonData(id):
    
    configCollection = config_collection()
    
    query_filter = {"_id": ObjectId(id)}
    
    #replace with aggregate
    strutureType = configCollection.find_one(query_filter)
    
    #error checking needed.
    
    return strutureType



#--------------------------------------------------------------------------------------------------------------
def write_structure_type_jsonData(id, structureType):
    
    configCollection = config_collection()
    
    #query_filter = {"_id": ObjectId(id)}
    #strutureType = configCollection.find_one(query_filter)
    
    #error checking needed.
    
    configCollection.update_one(
        {"_id": ObjectId(id)},  # Filter to find the document
        {"$set": structureType}                # Update operation
    )
    
#--------------------------------------------------------------------------------------------------------------
def add_structure(structure):
    
    structureAssetCollection = structure_asset_collection()
    
    
    #error checking needed.
    
    structureAssetCollection.insert_one(structure)


#--------------------------------------------------------------------------------------------------------------
def add_structure_type(structureType):
    
    configCollection = config_collection()
    
    #query_filter = {"_id": ObjectId(id)}
    #strutureType = configCollection.find_one(query_filter)
    
    #error checking needed.
    
    configCollection.insert_one(structureType)


#--------------------------------------------------------------------------------------------------------------
def remove_structure_type(id):
    
    configCollection = config_collection()
    
    #query_filter = {"_id": ObjectId(id)}
    #strutureType = configCollection.find_one(query_filter)
    
    #error checking needed.
    
    #configCollection.insert_one(structureType)
    result = configCollection.delete_one({"_id": ObjectId(id)})

