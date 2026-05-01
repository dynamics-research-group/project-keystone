import json

from flask import Blueprint, request, render_template, jsonify, current_app
from bson import ObjectId

from pbshm.authentication import authenticate_request
from pbshm.resources import (
    config_collection, 
    structure_asset_collection, 
    structure_inspection_collection, 
    structure_works_collection
)
from pbshm.structures import create_empty_structure_type_json,create_empty_structure_json


#Create the IMS Blueprint
bp = Blueprint(
    "ims",
    __name__,
    template_folder = "templates"
)

@bp.route("/ims/")
@authenticate_request("ims-test")
def blah():
    
    return render_template("messagepage.html", blahvar="Hello World")
   

#--------------------------------------------------------------------------------------------------------------
@bp.route("/ims/view_structures/<id>", methods=['GET', 'POST'])
@authenticate_request("ims-test")
def view_structures_page(id):
    '''
    
    
    
    '''
    
    # perform updates first, then check newly updated list
    if request.method == 'POST':
        
        #check from which section the button was clicked:
        action = request.form.get('action')
        
        # debug prints
        #print("Action: "+str(action))
        
        if action == "add":
        
            new_name = request.form.get('new_name', '').strip()
            
            print("new_name: "+new_name)
            print("id: "+id)
            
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
                
                
            
            #print("--------------data----------------")
            #print(json.dumps(data, indent=4, sort_keys=True))
            
            new_empty_structure = create_empty_structure_json(data,id)
            
            
            #print("--------------new empty----------------")
            #print(json.dumps(new_empty_structure, indent=4, sort_keys=True))
            
            
            
            new_empty_structure["name"] = new_name
            
            
            add_structure(new_empty_structure)
            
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
   

#--------------------------------------------------------------------------------------------------------------
@bp.route("/ims/list-page", methods=['GET', 'POST'])
@authenticate_request("ims-test")
def list_page():
    
    # perform updates first, then check newly updated list
    if request.method == 'POST':
        
        #check from which section the button was clicked:
        action = request.form.get('action')
        
        # debug prints
        #print("Action: "+str(action))
        
        if action == "add":
        
            new_name = request.form.get('new_name', '').strip()
            
            #print("new_name: "+new_name)
            
            new_structure_type = create_empty_structure_type_json()
            
            new_structure_type["name"] = new_name
            
            add_structure_type(new_structure_type)
            
        elif action == "remove":
            
            #index = request.form.get('struct_type_index')
            id = request.form.get('struct_type_id')
            
            #print("id: "+id)
            #print("index: "+index)
            
            remove_structure_type(id)
            
    
    #///////////////////////////////////////////////////////////////////
    # having performed any updates, we now check the list
    
    configCollection = config_collection()
    data = []
    
    
    sturturesList = configCollection.aggregate([
        # stage 1 match/find type = structure
        {
            "$match": { "type":"structure" }
        },
        #stage 2 project/filter for id,name
        {
            "$project": {
                "name" : 1,
                #"_id" : 1
            }
        }
    
    ])
    
    # sturturesList = configCollection.find({}, {"name": 1})

    
    for structure in sturturesList:
        
        data.append ( { "id":structure["_id"],"name":structure["name"] } )
        #print(structureName)
    
        
    
    return render_template("liststruturetypes.html", data=data)
   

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


#--------------------------------------------------------------------------------------------------------------
@bp.route("/ims/edit-type/<id>", methods=['GET', 'POST'])
@authenticate_request("ims-test")
def edit_structure_type(id):
    
    
    # dictionary contain names used internally and on page for metadata types
    metadata_type_switch = {
        "1": ["field","Text Field"],
        "2": ["numeric","Numeric"],
        "3": ["dropdown","Dropdown List"],
        "4": ["bool","Boolean"],
        "5": ["multiline","Multiline"],
        "6": ["date","Date"],
        "7": ["checkboxes","Checkboxes"],
}
    
    
    
    route = "/ims/ims/edit-type/" + str(id)
    #current_structure_type_json = current_app.config['STRUCTURE_TYPE_BASE']
    current_structure_type_json = get_structure_type_jsonData(id)
    
    #ensure the tabs are sorted by their order attribute (should be created sorted and remain so)...
    # current_structure_type_json['tabs'].sort(key=lambda x: x['order'])
    
    
    
    zones = current_structure_type_json["zones"]
    
    if request.method == 'POST':
        
        #check from which section the button was clicked:
        action = request.form.get('action')
        list_id = request.form.get('list_id')
        
        
        # debug prints
        print("Action: "+str(action))
        print("list_id: "+str(list_id))
        
        #print("ALL FORM DATA:", request.form)
        #print("FORM KEYS:", list(request.form.keys()))

        
        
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
                subtype_index = request.form.get('subtype_index')
                if subtype_index is not None:
                    try:
                        index = int(subtype_index)
                        if 0 <= index < len(subtypes):
                            subtypes.pop(index)
                    except ValueError:
                        pass
            elif 'clear' in request.form:
                subtypes.clear()
                
            # update the sub_types in app store
            current_structure_type_json["sub_types"] = subtypes
        
        
        #######################################################################################################
        ### MetaData section ###
        #######################################################################################################
        elif list_id == 'metadata':
            
            metadata = current_structure_type_json["metadata"]
            
            #--------------------------------------------------------------------------------------------------
            # add metadata section
            #--------------------------------------------------------------------------------------------------
            # Check which button was clicked
            if action == "add":
                # Add new item
                new_metadata_key = request.form.get('metadata_key', '').strip()
                new_metadata_label = request.form.get('metadata_label', '').strip()
                
                new_metadata_selected_type = request.form.get('metadata_selected_option')
                is_required = request.form.get('metadata_is_required')
                
                #print(f"Selected option: {new_metadata_selected_type}")
                if is_required:
                    # Checkbox was checked
                    #print(f"Checkbox is checked with value: {is_required}")
                    required_status = True
                else:
                    # Checkbox was unchecked
                    #print("Checkbox is unchecked")
                    required_status = False
                
                
                
                
                metadata_type_name = metadata_type_switch.get(new_metadata_selected_type,"Invalid type?!")[0]
                
                
                new_metadata = {
                                "key":new_metadata_key,
                                "label":new_metadata_label,
                                "type":metadata_type_name,
                                "required":required_status
                                }
                
                # if type == dropdown, then initilise values list
                #if metadata_type_name == metadata_type_switch["2"][0]: 
                new_metadata["values"] = []
                                
                # add new metadata to local list
                if new_metadata_key and new_metadata_label:
                    metadata.append(new_metadata)
            
            #--------------------------------------------------------------------------------------------------
            # remove metadata section
            #--------------------------------------------------------------------------------------------------
            elif action == "remove":
                
                # Remove item by index
                metadata_index = request.form.get('metadata_index')
                
                #print(f"Remove index: {metadata_index}")
                
                if metadata_index is not None:
                    try:
                        index = int(metadata_index)
                        if 0 <= index < len(metadata):
                            metadata.pop(index)
                    except ValueError:
                        pass
                        
            #--------------------------------------------------------------------------------------------------
            # Clear all metadata section
            #--------------------------------------------------------------------------------------------------
            elif 'clear' in request.form:
                metadata.clear()
                
            #--------------------------------------------------------------------------------------------------
            # remove metadata dropdown value section
            #--------------------------------------------------------------------------------------------------
            elif action == "remove_dropdown_value":
                # Remove item by index
                metadata_index = request.form.get('metadata_index')
                #value_index = request.form.get('value_index')
                value_index = request.form.get('bt_value_index')
                #valueRemove = request.form.get('dropdown_value')
                
                #print(f"MetaData  index: {metadata_index}")
                #print(f"Value to be Remove index: {value_index}")
                
                if metadata_index is not None:
                    try:
                        metadata_index_int = int(metadata_index)
                        value_index_int = int(value_index)
                        if 0 <= metadata_index_int < len(metadata):
                            if 0 <= value_index_int < len(metadata[metadata_index_int]):
                                metadata[metadata_index_int]["values"].pop(value_index_int)
                    except ValueError:
                        pass
            
            #--------------------------------------------------------------------------------------------------
            # add metadata dropdown value section
            #--------------------------------------------------------------------------------------------------
            elif action == "add_dropdown_value":
                
                metadata_index = request.form.get('metadata_index')
                
                new_metadata_key = request.form.get('new_dropdown_key', '').strip()
                new_metadata_label = request.form.get('new_dropdown_label', '').strip()
                
                
                if metadata_index is not None:
                    try:
                        metadata_index_int = int(metadata_index)
                        if 0 <= metadata_index_int < len(metadata):
                            new_value = {
                                "key":new_metadata_key,
                                "label":new_metadata_label
                            }
                            
                            metadata[metadata_index_int]["values"].append(new_value)
                    except ValueError:
                        pass
            

            #--------------------------------------------------------------------------------------------------
            # update metadata section
            #--------------------------------------------------------------------------------------------------            
            elif action == "update":
                
                #print("update")
                
                new_metadata_label = request.form.get('metadata_label_update', '').strip()
                metadata_index = request.form.get('metadata_index_update', '').strip()
                
                try:
                    metadata_index_int = int(metadata_index)
                    
                    
                    
                    if 0 <= metadata_index_int < len(metadata):
                        
                        # update label
                        metadata[metadata_index_int]["label"] = new_metadata_label
                        
                        if( metadata[metadata_index_int]["type"] == 'numeric'):
                            minValue = request.form.get('minValue', '').strip()
                            maxValue = request.form.get('maxValue', '').strip()
                            unit = request.form.get('unit', '').strip()
                            
                            #print("minValue: "+str(minValue))
                            #print("maxValue: "+str(maxValue))
                            #print("unit: "+str(unit))
                        
                            metadata[metadata_index_int]["values"] = [minValue,maxValue,unit]
                        
                        if(metadata[metadata_index_int]["type"] == 'date'):
                            date_format = request.form.get('date_format', '').strip()
                            
                            
                            #print("date_format: "+str(date_format))
                            
                            metadata[metadata_index_int]["values"] = [date_format]
                            
                        if(metadata[metadata_index_int]["type"] == 'dropdown'):
                            
                            for index, value in enumerate(metadata[metadata_index_int]["values"]):
                                print("index:"+str(index))
                                print("Value:" + json.dumps(value, indent=4, sort_keys=True))
                                new_value_label = request.form.get('dropdown_item_label_'+str(index), '').strip()
                                value['label']=new_value_label
                        
                except ValueError:
                    pass
                
                
            #--------------------------------------------------------------------------------------------------    
            # update the metadata in app store
            current_structure_type_json["metadata"] = metadata
            
        #######################################################################################################
        ### Tabs section ###
        #######################################################################################################
        elif list_id == 'tabs':
            
            tabs = current_structure_type_json["tabs"]
            
            #--------------------------------------------------------------------------------------------------
            # add tabs section
            #--------------------------------------------------------------------------------------------------
            # Check which button was clicked
            if action == "add":
                
                
                
                # get data from page
                new_tab_name = request.form.get('tab_name', '').strip()
                new_tab_type_selected_option = request.form.get('tab_type_selected_option')
                
                
                # debug print
                #print("label: "+new_tab_name)
                #print(f"Selected option: {new_tab_type_selected_option}")
                
                # create new tab to insert
                new_tab = {
                                "name":new_tab_name,
                                "type":new_tab_type_selected_option,
                                "order":str(len(tabs)+1),
                                
                                }
                
                # if type == tab, then initilise values/metadata list
                if new_tab_type_selected_option == "metadata": 
                    new_tab["metadata"] = []
                                
                # # add new tab to local list
                if new_tab_name:
                    tabs.append(new_tab)
                    
            #--------------------------------------------------------------------------------------------------
            # remove tabs section
            #--------------------------------------------------------------------------------------------------
            # Check which button was clicked
            elif action == "remove":
                
                
                # Remove item by index
                tab_index = request.form.get('tab_index')
                
                #print(f"Remove index: {tab_index}")
                
                if tab_index is not None:
                    try:
                        index = int(tab_index)
                        if 0 <= index < len(tabs):
                            tabs.pop(index)
                    except ValueError:
                        pass
                        
            #--------------------------------------------------------------------------------------------------
            # Clear all tab section
            #--------------------------------------------------------------------------------------------------
            elif action == 'clearAll':
                tabs.clear()
                
            #--------------------------------------------------------------------------------------------------
            # update tab section
            #--------------------------------------------------------------------------------------------------            
            elif action == "update":
                
                #print("update")
                
                new_tab_name = request.form.get('tab_name_update', '').strip()
                
                tab_index = request.form.get('tabs_index_update', '').strip()
                
                try:
                    tab_index_int = int(tab_index)
                    
                    if 0 <= tab_index_int < len(tabs):
                        
                        # update label
                        tabs[tab_index_int]["name"] = new_tab_name
                        
                except ValueError:
                    pass
            

            #--------------------------------------------------------------------------------------------------
            # add tab metadata dropdown value section
            #--------------------------------------------------------------------------------------------------
            elif action == "add_dropdown_value":
                
                tabs_index = request.form.get('tabs_index')
                
                tab_metadata_selected_option = request.form.get('tab_metadata_selected_option')
                
                #print("tab_metadata_selected_option  retrieval: {"+str(tab_metadata_selected_option)+"}")
                
                if tabs_index is not None:
                    try:
                        tabs_index_int = int(tabs_index)
                        if 0 <= tabs_index_int < len(tabs):
                            tabs[tabs_index_int]["metadata"].append(tab_metadata_selected_option)
                    except ValueError:
                        pass
            
            
            #--------------------------------------------------------------------------------------------------
            # remove tab metadata dropdown value section
            #--------------------------------------------------------------------------------------------------
            elif action == "remove_dropdown_value":
                # Remove item by index
                tabdata_index = request.form.get('tabdata_index')
                value_index = request.form.get('value_index')
                #valueRemove = request.form.get('dropdown_value')
                
                #print(f"tabs  index: {tabdata_index}")
                #print(f"Value to be Remove index: {value_index}")
                
                if tabdata_index is not None:
                    try:
                        tabdata_index_int = int(tabdata_index)
                        value_index_int = int(value_index)
                        if 0 <= tabdata_index_int < len(tabs):
                            if 0 <= value_index_int < len(tabs[tabdata_index_int]):
                                tabs[tabdata_index_int]["metadata"].pop(value_index_int)
                    except ValueError:
                        pass
            
            #--------------------------------------------------------------------------------------------------
            # Move tab section up
            #--------------------------------------------------------------------------------------------------
            elif action == 'move_up':
                
                index_str = request.form.get('tab_index')
                
                print(f"tabs  index: {index_str}")
                
                try:
                    
                    index = int(index_str)
                
                    # Swap order attributes
                    tabs[index]['order'], tabs[index - 1]['order'] = \
                        tabs[index - 1]['order'], tabs[index]['order']
                    
                    # Swap positions in list
                    tabs[index], tabs[index - 1] = tabs[index - 1], tabs[index]
                    
                    # # Optional: renumber all orders to keep sequential (0,1,2...)
                    # for i, tabs in enumerate(tabs):
                        # tabs['order'] = i
                except ValueError:
                        pass        
            
            #--------------------------------------------------------------------------------------------------
            # Move tab section down
            #--------------------------------------------------------------------------------------------------
            elif action == 'move_down':
                
                index_str = request.form.get('tab_index')
                
                print(f"tabs  index: {index_str}")
                
                
                try:
                    
                    index = int(index_str)
                    
                    # Swap order attributes
                    tabs[index]['order'], tabs[index + 1]['order'] = \
                        tabs[index + 1]['order'], tabs[index]['order']
                    
                    # Swap positions in list
                    tabs[index], tabs[index + 1] = tabs[index + 1], tabs[index]
                    
                    # # Optional: renumber all orders to keep sequential (0,1,2...)
                    # for i, tabs in enumerate(tabs):
                        # tabs['order'] = i
                except ValueError:
                    pass
            
            
            
            
             

            
            #--------------------------------------------------------------------------------------------------
            # update the tabs in current structure type
            current_structure_type_json["tabs"] = tabs            
        
        #######################################################################################################
        ### default section ###
        #######################################################################################################
        else:
            #except ValueError:
            print("No list ID detected.")
    #==========================================================================================================
    # end of big if block/switch statement
    #==========================================================================================================
    
    # update current app store structure type
    #current_app.config['STRUCTURE_TYPE_BASE'] = current_structure_type_json
    write_structure_type_jsonData(id, current_structure_type_json)
    
    
    
    return render_template("editstructuretypepage.html",
                            zones=zones, 
                            route=route,
                            current_structure_type_json = current_structure_type_json,
                            metadata_type_switch=metadata_type_switch,
                            id=id
                            )



#--------------------------------------------------------------------------------------------------------------