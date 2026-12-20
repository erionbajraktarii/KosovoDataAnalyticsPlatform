"""Mjete te perbashketa per testet. Testet NUK perdorin internet as databaze."""
import logging

import pytest


@pytest.fixture(autouse=True)
def no_log_file():
    """Testet mos shkruajne ne logs/pipeline.log: hiq handler-at e skedarit nga logger-at e projektit."""
    for logger in logging.Logger.manager.loggerDict.values():
        if isinstance(logger, logging.Logger):
            for handler in list(logger.handlers):
                if isinstance(handler, logging.FileHandler):
                    logger.removeHandler(handler)
    yield


def pxweb_bronze(register_id: str, variables: list[tuple[str, list[tuple[str, str]]]],
                 rows: list[tuple[list[str], str]], title: str = "Tabela test") -> dict:
    """Nderto nje skedar Bronze te vogel ne formen e PxWeb.

    variables: [("Gjinia", [("0", "Meshkuj"), ...]), ...]; rows: [(["0", "2024"], "43.2"), ...]
    """
    return {
        "register_id": register_id,
        "downloaded_at_utc": "2026-12-20T23:16:57+00:00",
        "metadata": {
            "title": title,
            "variables": [
                {"code": code, "text": code, "values": [v for v, _ in values], "valueTexts": [t for _, t in values]}
                for code, values in variables
            ],
        },
        "response": {"data": [{"key": key, "values": [value]} for key, value in rows]},
    }
