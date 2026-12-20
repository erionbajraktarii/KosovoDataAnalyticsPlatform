"""ndihmus per me lexu edhe shkru files"""
import json
from datetime import datetime, timezone
from pathlib import Path

from config import settings


def utc_now_iso() -> str:
    """Data e tanishme ne UTC p.sh '2026-11-09T11:58:03+00:00'."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def bronze_file_prefix(name: str) -> str:
    """'POP-01' -> 'POP_01', 'NY.GDP.MKTP.CD' -> 'NY_GDP_MKTP_CD'.

    Rregulla e VETME per emrat e skedareve Bronze: e perdorin edhe ruajtja (save_bronze_json)
    edhe leximi (latest_bronze_file), qe te dy te mos ndahen kurre.
    """
    return name.replace(".", "_").replace("-", "_")


def save_bronze_json(content: dict, source_folder: str, name: str) -> Path:
    """Bone save ni raw download si data/bronze/<source_folder>/<prefix>_<UTC time>.json."""
    folder = settings.BRONZE_DIR / source_folder
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = folder / f"{bronze_file_prefix(name)}_{stamp}.json"
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
    return path