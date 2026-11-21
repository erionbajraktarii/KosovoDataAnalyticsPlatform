"""bon download popullsin nga ASK dhe i ruan te dhenat raw ne bronze (me gabime)"""
import requests

from config import settings
from config.sources import ASK_API_BASE_URL, ASK_TABLES
from src.database import audit
from src.ingestion import pxweb
from src.utils.file_utils import save_bronze_json, utc_now_iso
from src.utils.logger import get_logger

logger = get_logger(__name__)

PIPELINE_NAME =  "ask_population"
POPULATION_TABLES = ["POP-01", "POP-04"]  # regjistron id nga docs/regjistri_i_burimeve.csv


def fetch_table(register_id: str) -> dict:
    """Download nje tabel: metadaten e saj ne fillim pastaj te gjitha data"""
    table = ASK_TABLES[register_id]
    url = pxweb.table_url(ASK_API_BASE_URL, table["path"])

    metadata = pxweb.get_metadata(url)
    query = pxweb.build_full_query(metadata)
    logger.info(
        "%s: '%s' - %s variables, %s cells requested",
        register_id, metadata.get("title"), len(metadata["variables"]), pxweb.count_cells(metadata),
    )

    response = pxweb.post_query(url, query)
    logger.info("%s: received %s data rows", register_id, len(response["data"]))

    return {
        "source": "ASKdata PxWeb API v1",
        "register_id": register_id,
        "table_path": table["path"],
        "request_url": url,
        "downloaded_at_utc": utc_now_iso(),
        "metadata": metadata,    # variable names, codes and Albanian labels, unchanged
        "query": query,          # exactly what we asked for
        "response": response,    # the API's answer, unchanged
    }


def run() -> list:
    """Downloado gjith tabelat e popullsis. Nje deshtim nuk i nal tjerat"""
    saved, failed = [], []
    for register_id in POPULATION_TABLES:
        run_id = audit.start_run(PIPELINE_NAME, register_id)
        try:
            result = fetch_table(register_id)
            path = save_bronze_json(result, "ask", register_id)
            logger.info("%s: saved to %s", register_id, path.name)
            audit.finish_run(
                run_id, "Succeeded",
                rows_read=len(result["response"]["data"]),
                output_file=str(path.relative_to(settings.PROJECT_ROOT)),
            )
            saved.append(path)
        except (requests.RequestException, pxweb.PxWebError, KeyError, ValueError) as error:
            logger.error("%s: download failed - %s", register_id, error)
            audit.finish_run(run_id, "Failed", error_message=str(error))
            failed.append(register_id)

    logger.info("ASK popullata perfundoj:  %s saved, %s failed", len(saved), len(failed))
    return saved


if __name__ == "__main__":
    run()

