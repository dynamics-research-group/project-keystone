from flask import Blueprint, request, render_template, jsonify, current_app

from pbshm.authentication import authenticate_request
from pbshm.ims_db_utils import (
    config_collection,
    create_empty_structure_type_json
)

# #Create the IMS Blueprint
# bp = Blueprint(
    # "ims",
    # __name__,
    # template_folder = "templates"
# )
from pbshm.ims.edit_structure_types_page import bp

@bp.route("/ims/list-page", methods=['GET', 'POST'])
@authenticate_request("ims-test")
def list_structures_types_page():
    '''Return a Flask template to a List page for Structure types in the database.
    
    The function allow for interactions with the given the set of structures types in
    the database

    This includes:
        -adding a new structure
        
    Return:
        str: the rendered HTML context for the list structures types page
    
    '''
    # note perform last button click before checking updated list
    if request.method == 'POST':
        action = request.form.get('action')
        if action == "add":
            new_name = request.form.get('new_name', '').strip()
            new_structure_type = create_empty_structure_type_json()
            new_structure_type["name"] = new_name
            add_structure_type(new_structure_type)
        elif action == "remove":
            id = request.form.get('struct_type_id')
            remove_structure_type(id)
    data = []
    for structure in config_collection().aggregate([
                { "$match": { "type":"structure" } },
                {
                    "$project": {
                        "name" : 1
                    }
                }
            ]):
                data.append ( 
                    {
                        "id":structure["_id"],
                        "name":structure["name"]
                    } 
                )
    
    return render_template("liststruturetypes.html", data=data)
