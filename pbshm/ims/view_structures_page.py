from flask import Blueprint, request, render_template, jsonify, current_app
from bson import ObjectId

from pbshm.authentication import authenticate_request
from pbshm.ims_db_utils import (
    config_collection,
    structure_asset_collection,
    add_structure,
    create_empty_structure_type_json,
    create_empty_structure_json
)

# #Create the IMS Blueprint
# bp = Blueprint(
    # "ims",
    # __name__,
    # template_folder = "templates"
# )
from pbshm.ims.edit_structure_types_page import bp

@bp.route("/ims/view_structures/<id>", methods=['GET', 'POST'])
@authenticate_request("ims-test")
def view_structures_page(id):
    '''Return a Flask template to a View page for individual Structures in the database.
    
    The function allow for interactions with the given set of structures, given the ID of their
     type.

    This includes:
        -adding a new structure
    
    Args:
        id (MongoDB objectID string): The ID string of the structure type which links all similar 
                                        structures
        
    Return:
        str: the rendered HTML context for the view structures page
    
    '''

    if request.method == 'POST':
        action = request.form.get('action')
        if action == "add":
            new_name = request.form.get('new_name', '').strip()
            # get the structure type json
            for structure in config_collection().aggregate([
                { "$match": { "_id":ObjectId(id) } },
                {
                    "$project": {
                        "name" : 1,
                        "metadata": 1,
                    }
                },
                { "$limit": 1 }
            ]):
                data = { 
                    "id":str(structure["_id"]),
                     "name":structure["name"],
                     "metadata":structure["metadata"],
                } 
            # create empty structure based on structure type
            new_empty_structure = create_empty_structure_json(data,id)
            new_empty_structure["name"] = new_name
            # add the structure type to 
            
            add_structure(new_empty_structure)
            
            
            ### TODO ###
        # elif action == "remove":
            
            # #index = request.form.get('struct_type_index')
            # id = request.form.get('struct_type_id')
            
            # #print("id: "+id)
            # #print("index: "+index)
            
            # remove_structure_type(id)
            
    
    
    
    #///////////////////////////////////////////////////////////////////
    # having performed any updates, we now check the list
    
    structureAssetCollection = structure_asset_collection()
    data = []
    
    
    sturturesList = structureAssetCollection.aggregate([
        # stage 1 match/find type = structure
        {
            "$match": { "type":id }
        },
        #stage 2 project/filter for id,name
        {
            "$project": {
                "name" : 1,
            }
        }
    
    ])


    
    for structure in sturturesList:
        
        data.append ( { "id":structure["_id"],"name":structure["name"] } )
        #print(structureName)
    
        
    
    return render_template("viewstructurespage.html", data=data, id=id)