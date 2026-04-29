




#--------------------------------------------------------------------------------------------------------------
def create_empty_structure_type_json():

    new_structure_type = {
    
        #"descriptor": ?,
        "type" : "structure",
        "name": "",
        "sub_types": [ ],
        "zones": [ ],
        "metadata": [ ],
        "tabs": [ ],
        "inspections": { ##############?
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

    return new_structure_type

#--------------------------------------------------------------------------------------------------------------
def create_empty_structure_json(structure_type, id):
    
    new_structure = {
        "type" : id
    
    }
    
    for metadata in structure_type["metadata"]:
        
        #print(metadata)
    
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