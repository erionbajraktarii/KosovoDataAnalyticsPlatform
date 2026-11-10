"""Downladon indicator t'world bank te kosoves edhe i run dhanat raw (ashtu siq jan me gabime) ne shtrresen bronze"""
from datetime import date
import requests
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
from src.database import audit
from src.utils.file_utils import save_bronze_json, utc_now_iso
from src.utils.logger import get_logger

logger = get_logger(__name__)

PIPELINE_NAME = "world_bank"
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
        response.raise_for_status()  # stop ne erroret e HTTPs p.sh 404 ose 500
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
        "downloaded_at_utc": utc_now_iso(),
        "total_records": int(pages[0][0]["total"]),
        "pages": pages,  # pergjigjet e API's, te pandryshume
    }

def run() -> list:
    """Downloado gjith indicators te konfigurum. Nje deshtim nuk i nal te tjeret."""
    saved, failed = [], []
    for code, details in WORLD_BANK_INDICATORS.items():
        run_id = audit.start_run(PIPELINE_NAME, details["register_id"])
        try:
            result = fetch_indicator(code)
            path = save_bronze_json(result, "world_bank", code)
            logger.info("%s: saved %s records to %s", code, result["total_records"], path.name)
            if result["total_records"] == 0:
                logger.warning("%s: API nuk kthej ndonje te dhene per Kosoven", code)
            audit.finish_run(
                run_id, "Succeeded",
                rows_read=result["total_records"],
                output_file=str(path.relative_to(settings.PROJECT_ROOT)),
            )
            saved.append(path)
        except (requests.RequestException, WorldBankAPIError, KeyError, ValueError) as error:
            logger.error("%s: download failed - %s", code, error)
            audit.finish_run(run_id, "Failed", error_message=str(error))
            failed.append(code)

    logger.info("World Bank finished: %s saved, %s failed", len(saved), len(failed))
    return saved


if __name__ == "__main__":
    run()