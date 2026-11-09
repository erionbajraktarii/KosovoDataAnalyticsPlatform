"""ndihmus per me lexu edhe shkru files"""
import json
from datetime import datetime, timezone
from pathlib import Path

from config import settings


def utc_now_iso() -> str:
    """Data e tanishme ne UTC p.sh '2026-11-09T11:58:03+00:00'."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save_bronze_json(content: dict, source_folder: str, name: str) -> Path:
    """Bone save ni raw download si data/bronze/<source_folder>/<name>_<UTC time>.json."""
    folder = settings.BRONZE_DIR / source_folder
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_name = name.replace(".", "_").replace("-", "_")
    path = folder / f"{safe_name}_{stamp}.json"
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
    return path