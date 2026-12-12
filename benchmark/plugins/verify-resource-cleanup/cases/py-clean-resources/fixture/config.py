import json


def read_config(path: str) -> dict:
    with open(path) as handle:
        data = json.load(handle)
    return data
