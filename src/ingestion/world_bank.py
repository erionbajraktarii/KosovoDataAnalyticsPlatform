"""Downladon indicator t'world bank te kosoves edhe i run dhanat raw (ashtu siq jan me gabime) ne shtrresen bronze"""
import json
from datetime import date, datetime, timezone
from pathlib import Path

import requests

from config import settings
from config.sources import (
    WORLD_BANK_BASE_URL,
    WORLD_BANK_COUNTRY,
    WORLD_BANK_INDICATORS,
    WORLD_BANK_START_YEAR,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

OUTPUT_DIR = settings.BRONZE_DIR / "world_bank"
PER_PAGE = 1000      # mjaft e madhe sa per nje faqe te mbaj te gjith serit
TIMEOUT_SECONDS = 30
MAX_PAGES = 50       # stop per siguri qe t'mos bon loop nje bug gjith kohen


class WorldBankAPIError(Exception):
    """API kthen pergjigje, por kthen error ne vend te dhenave"""


def fetch_indicator(indicator_code: str) -> dict:
    """Downloado qdo faqe te nje indikatori dhe boni return me detaje te downloadit"""
    url = f"{WORLD_BANK_BASE_URL}/country/{WORLD_BANK_COUNTRY}/indicator/{indicator_code}"
    params = {
        "format": "json",
        "per_page": PER_PAGE,
        "date": f"{WORLD_BANK_START_YEAR}:{date.today().year}",
        "page": 1,
    }

    pages = []
    while True:
        response = requests.get(url, params=params, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()  # stop on HTTP errors such as 404 or 500
        payload = response.json()

        # Errorat kthehen si [{"message": [{"id": "120", "key": "Invalid value", ...}]}]
        if len(payload) == 1 and isinstance(payload[0], dict) and "message" in payload[0]:
            raise WorldBankAPIError(f"{indicator_code}: {payload[0]['message']}")

        paging, records = payload[0], payload[1] or []  # records eshte None kur ska data
        pages.append(payload)
        logger.info(
            "%s: page %s of %s, %s records",
            indicator_code, paging["page"], paging["pages"], len(records),
        )

        if int(paging["page"]) >= int(paging["pages"]) or params["page"] >= MAX_PAGES:
            break
        params["page"] += 1

    return {
        "source": "World Bank Indicators API v2",
        "indicator_code": indicator_code,
        "request_url": url,
        "request_params": {k: v for k, v in params.items() if k != "page"},
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total_records": int(pages[0][0]["total"]),
        "pages": pages,  # pergjigjet e API's, te pandryshume
    }


def save_raw(result: dict) -> Path:
    """bone save ni download si ni JSON file ne data/bronze/world_bank/."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    file_name = f"{result['indicator_code'].replace('.', '_')}_{stamp}.json"
    path = OUTPUT_DIR / file_name
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def run() -> list[Path]:
    """Downlado te gjith indicators te konfigurum, nje e deshtume nuk i prish tgjitha"""
    saved, failed = [], []
    for code in WORLD_BANK_INDICATORS:
        try:
            result = fetch_indicator(code)
            path = save_raw(result)
            logger.info("%s: saved %s records to %s", code, result["total_records"], path.name)
            if result["total_records"] == 0:
                logger.warning("%s: API nuk kthej te dhena per Kosoven", code)
            saved.append(path)
        except (requests.RequestException, WorldBankAPIError, KeyError, ValueError) as error:
            logger.error("%s: download deshtoj - %s", code, error)
            failed.append(code)

    logger.info("World Bank finished: %s saved, %s failed", len(saved), len(failed))
    return saved


if __name__ == "__main__":
    run()