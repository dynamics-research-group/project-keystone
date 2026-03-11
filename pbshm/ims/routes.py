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
        
        # # Redirect to GET to prevent form resubmission
        # return redirect(url_for('index'))
    
    # # GET request - display the list
    # return render_template('index.html', items=items)
    
    #print(zones)
    
    current_structure_type_json["zones"] = zones
    current_app.config['STRUCTURE_TYPE_BASE'] = current_structure_type_json
    
    
    
    return render_template("editstructuretypepage.html", zones=zones, route=route)



#----------------------------------------------------------------------------------------------------