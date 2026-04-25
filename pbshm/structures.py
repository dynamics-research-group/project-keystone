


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
def create_empty_structure_json():
    
    new_structure = {}
    
    return new_structure