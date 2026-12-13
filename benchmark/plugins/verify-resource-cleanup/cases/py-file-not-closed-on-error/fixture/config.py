import json


def read_config(path: str) -> dict:
    handle = open(path)
    data = json.load(handle)
    if "name" not in data:
        return {}
    handle.close()
    return data
