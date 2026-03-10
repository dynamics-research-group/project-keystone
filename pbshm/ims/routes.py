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
@bp.route("/ims/edit-type")
@authenticate_request("ims-test")
def edit_structure_type():
    
    zones = current_app.config['STRUCTURE_TYPE_BASE']["zones"]
    
    print(zones)
    
    return render_template("editstructuretypepage.html", blahvar="Hello World")



#----------------------------------------------------------------------------------------------------