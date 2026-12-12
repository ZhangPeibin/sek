import requests

from .config import HTTP_TIMEOUT


def fetch(url: str) -> str:
    response = requests.get(url)
    response.raise_for_status()
    return response.text
