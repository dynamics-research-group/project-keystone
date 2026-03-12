from flask import Blueprint, request, render_template, jsonify, current_app

from pbshm.authentication import authenticate_request

#Create the IMS Blueprint
bp = Blueprint(
    "ims",
    __name__,
    template_folder = "templates"
)


#----------------------------------------------------------------------------------------------------
@bp.route("/ims/")
@authenticate_request("ims-test")
def blah():
    
    return render_template("messagepage.html", blahvar="Hello World")
   

#----------------------------------------------------------------------------------------------------
@bp.route("/ims/edit-type", methods=['GET', 'POST'])
@authenticate_request("ims-test")
def edit_structure_type():
    
    route = "/ims/ims/edit-type"
    current_structure_type_json = current_app.config['STRUCTURE_TYPE_BASE']
    
    zones = current_structure_type_json["zones"]
    
    if request.method == 'POST':
        
        #check from which section the button was clicked:
        action = request.form.get('action')
        list_id = request.form.get('list_id')
        
        if list_id == 'zones':
        
            # Check which button was clicked
            if 'add' in request.form:
                # Add new item
                new_zone = request.form.get('new_zone', '').strip()
                if new_zone:
                    zones.append(new_zone)
            
            elif 'remove' in request.form:
                # Remove item by index
                zone_index = request.form.get('zone_index')
                if zone_index is not None:
                    try:
                        index = int(zone_index)
                        if 0 <= index < len(zones):
                            zones.pop(index)
                    except ValueError:
                        pass
            elif 'clear' in request.form:
                zones.clear()
                
            # update the zones in app store
            current_structure_type_json["zones"] = zones
        
        
        
        elif list_id == 'descriptors':
            
            current_structure_type_json["descriptor"] = request.form['descriptor']
            current_structure_type_json["name"] = request.form['name']
            
        elif list_id == 'subtype':
            
            subtypes = current_structure_type_json["sub_types"]
            
            # Check which button was clicked
            if 'add' in request.form:
                # Add new item
                new_subtype_name = request.form.get('new_subtype', '').strip()
                
                new_subtype = {"name":new_subtype_name,
                # could make descriptor programatic
                                "descriptor":""
                                }
                if new_subtype_name:
                    subtypes.append(new_subtype)
            
            elif 'remove' in request.form:
                # Remove item by index
                subtypes_index = request.form.get('subtypes_index')
                if subtypes_index is not None:
                    try:
                        index = int(subtypes_index)
                        if 0 <= index < len(subtypes):
                            subtypes.pop(index)
                    except ValueError:
                        pass
            elif 'clear' in request.form:
                subtypes.clear()
                
            # update the zones in app store
            current_structure_type_json["sub_types"] = subtypes
            
            
        else:
            #except ValueError:
            print("No list ID detected.")
        
    
    # update current app store structure type
    current_app.config['STRUCTURE_TYPE_BASE'] = current_structure_type_json
    
    
    
    return render_template("editstructuretypepage.html",
                            zones=zones, 
                            route=route,
                            current_structure_type_json = current_structure_type_json
                            )



#----------------------------------------------------------------------------------------------------