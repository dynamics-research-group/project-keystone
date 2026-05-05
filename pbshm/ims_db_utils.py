import pymongo
from flask import current_app, g
from bson import ObjectId

from pbshm.db import db_connect

def config_collection():
    '''
    Returns the config collection from the database
    
    Return:
        mongoDB collection: The config collection
    '''
    if "config_collection" not in g:
        g.config_collection = db_connect()[current_app.config["CONFIG_COLLECTION"]]
    return g.config_collection

def structure_asset_collection():
    '''
    Returns the assets collection from the database
    
    Return:
        mongoDB collection: The assets collection
    '''
    if "structure_asset_collection" not in g:
        g.structure_asset_collection = db_connect()[current_app.config["STRUCTURE_ASSET_COLLECTION"]]
    return g.structure_asset_collection

def structure_inspection_collection():
    '''
    Returns the inspections collection from the database
    
    Return:
        mongoDB collection: The inspections collection
    '''
    if "structure_inspection_collection" not in g:
        g.structure_inspection_collection = db_connect()[current_app.config["STRUCTURE_INSPECTION_COLLECTION"]]
    return g.structure_inspection_collection

def structure_works_collection():
    '''
    Returns the inspections collection from the database
    
    Return:
        mongoDB collection: The inspections collection
    '''
    if "structure_works_collection" not in g:
        g.structure_works_collection = db_connect()[current_app.config["STRUCTURE_WORKS_COLLECTION"]]
    return g.structure_works_collection

def get_structure_type_jsonData(id):
    '''
    Returns structure type json data from database given the type ID
   
    Args:
        id (MongoDB objectID string): The ID string of the structure type which links all similar 
                                        structures
        
    Return:
        json: The structure type json
    
    '''
    strutureType = config_collection().aggregate([
            { "$match": { "_id":ObjectId(id) } },
            {"$limit": 1}
        ])
    return next(strutureType, None)

def write_structure_type_jsonData(id, structureType):
    '''
    Writes a structure type json data from database given the type ID and structure type
   
    Args:
        id (MongoDB objectID string): The ID string of the structure type which links all similar 
                                        structures
        structureType: The json ojbect describing the structure type
    '''
    config_collection().update_one(
        {"_id": ObjectId(id)},
        {"$set": structureType}
    )
    
def add_structure(structure):
    '''
    adds the given structure the asset structures database
   
    Args:
        structure: A json document describing the structure
    '''
    structure_asset_collection().insert_one(structure)

def add_structure_type(structureType):
    '''
    adds the given structure type the config collection in the database
   
    Args:
        structure: A json document describing the structure type
    '''
    config_collection().insert_one(structureType)

def remove_structure_type(id):
    '''
    Removes the given structure type the config collection in the database
   
    Args:
        id: Mongodb object id string for the structure type to be removed
    '''
    config_collection().delete_one({"_id": ObjectId(id)})
    
def create_empty_structure_type_json():
    '''
    Returns an empty structure type json data
       
    Return:
        json: The empty structure type json
    
    '''
    return {
    
        #"descriptor": ?,
        "type" : "structure",
        "name": "",
        "sub_types": [ ],
        "zones": [ ],
        "metadata": [ ],
        "tabs": [ ],
        "inspections": { ############## TODO ##############
            "types": [],
            "scoring": {
                "segment": {
                    "extent": {
                        "values": [
                            1,
                            2,
                            3,
                            4,
                            5,
                            6,
                            7,
                            8,
                            9,
                            10
                        ],
                        "labels": [
                            1,
                            2,
                            3,
                            4,
                            5,
                            6,
                            7,
                            8,
                            9,
                            10
                        ],
                        "type": "manual"
                    },
                    "severity": {
                        "values": [
                            1,
                            2,
                            3,
                            4,
                            5
                        ],
                        "labels": [
                            "A",
                            "B",
                            "C",
                            "D",
                            "E"
                        ],
                        "type": "manual"
                    },
                    "score": {
                        "formula": "{$extent}x{$severity}",
                        "type": "automatic"
                    }
                },
                "structure": {
                    "score": {
                        "formula": "{$extent}x{$severity}",
                        "type": "automatic"
                    }
                }
            }
        }
    }

def create_empty_structure_json(structure_type, id):
    '''
    Returns an empty structure json data given the structure type json and ObjectID
    
    Args:
        structure_type: The json object describing the structure type to be used template for this structure
        id: Mongodb object id string for the structure type


    Return:
        json: The empty structure json
    
    '''
    
    new_structure = {
        "type" : id
    
    }
    
    for metadata in structure_type["metadata"]:
    
        if metadata["type"] == "field":
            new_structure[metadata["key"]] = ""
        elif metadata["type"] == "numeric":
            if len(metadata["values"])>1:
                new_structure[metadata["key"]] = metadata["values"][0] # zero index is minimum value
            else:
                new_structure[metadata["key"]] = None
        elif metadata["type"] == "dropdown":
            if len(metadata["values"])>1:
                new_structure[metadata["key"]] = metadata["values"][0] # zero index first value
            else:
                new_structure[metadata["key"]] = None
        elif metadata["type"] == "bool":
            new_structure[metadata["key"]] = False
        elif metadata["type"] == "multiline":
            new_structure[metadata["key"]] = ""
        elif metadata["type"] == "date":
            new_structure[metadata["key"]] = None
        # end of metadata type switch

    return new_structure