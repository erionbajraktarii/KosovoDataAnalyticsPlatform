"""client i vogel per PxWeb API v1, sistemi qe menaxhon ASKdata."""
import json
import math
import time
from urllib.parse import quote

import requests

TIMEOUT_SECONDS = 60
PAUSE_SECONDS = 1  # PxWeb servers limitojn sa requesta munesh mi dergu


class PxWebError(Exception):
    """API kthej pergjigje, por jo qka nje tabel PxWeb duhet t kthej """


def table_url(base_url: str, table_path: str) -> str:
    """bon join URL baz edhe ni path te tabeles, bon encode hapsirat edhe karakterat special."""
    return f"{base_url}/{quote(table_path)}"


def _read_json(response: requests.Response):
    """Dekodo nje pergjigje JSON; 'utf-8-sig' gjithashtu merret me nje byte-order mark ne fillim"""
    return json.loads(response.content.decode("utf-8-sig"))


def get_metadata(url: str) -> dict:
    """bone GET nje tabel URL: bon return nje titull the variablat me te gjith detajet e kodit"""
    response = requests.get(url, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    metadata = _read_json(response)
    if not isinstance(metadata, dict) or "variables" not in metadata:
        raise PxWebError(f"Asnje 'variables' ne pergjigjen nga {url} - a eshte kjo nje tabel URL?")
    return metadata


def build_full_query(metadata: dict) -> dict:
    """Nderto nje query qe bon select cdo vler te te gjitha variablav qe jane listuar posaqerisht."""
    return {
        "query": [
            {"code": variable["code"], "selection": {"filter": "item", "values": variable["values"]}}
            for variable in metadata["variables"]
        ],
        "response": {"format": "json"},
    }


def count_cells(metadata: dict) -> int:
    """Sa numra mund ti kerkoj query e plot (serverat refuzojn query qe jane shume te mdhaja)."""
    return math.prod(len(variable["values"]) for variable in metadata["variables"])


def post_query(url: str, query: dict) -> dict:
    """bon POST nje query te nje tabel URL dhe bon return data."""
    time.sleep(PAUSE_SECONDS)
    response = requests.post(url, json=query, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    data = _read_json(response)
    if not isinstance(data, dict) or "data" not in data:
        raise PxWebError(f"Asnje 'data' ne pergjigjen nga {url}")
    return data