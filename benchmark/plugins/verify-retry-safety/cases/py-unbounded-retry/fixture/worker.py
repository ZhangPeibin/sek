import time

import requests


def send(url: str, payload: dict) -> requests.Response:
    while True:
        try:
            return requests.post(url, json=payload)
        except requests.RequestException:
            time.sleep(1)
