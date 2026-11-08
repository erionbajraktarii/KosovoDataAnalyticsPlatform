"""Settingsat e pergjithshem te projektit lexo nga .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

# Project root = folderi qe permban config/, src/, data/ ...
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Lexo .env prej project root kudo ne cilin folder terminali gjendet
load_dotenv(PROJECT_ROOT / ".env")


def _required(name: str) -> str:
    """Return a setting from .env, or stop with a clear message if it is missing."""
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing setting '{name}' in .env (see .env.example).")
    return value


# Database
DB_SERVER = _required("DB_SERVER")
DB_NAME = _required("DB_NAME")
DB_DRIVER = _required("DB_DRIVER")
DB_TRUST_SERVER_CERTIFICATE = os.getenv("DB_TRUST_SERVER_CERTIFICATE", "yes")

# Folders
DATA_DIR = PROJECT_ROOT / "data"
BRONZE_DIR = DATA_DIR / "bronze"
SILVER_DIR = DATA_DIR / "silver"
LOG_DIR = PROJECT_ROOT / "logs"