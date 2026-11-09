"""logger i shperndar shkrun mesazhe n'terminal edhe te logs/pipeline.log."""
import logging

from config import settings


def get_logger(name: str) -> logging.Logger:
    """bone return ni logger qe bon print ne terminal edhe shton te logs/pipeline.log."""
    logger = logging.getLogger(name)
    if logger.handlers:  # veqse e vendosur mos vendos loggera dy her
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    settings.LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = logging.FileHandler(settings.LOG_DIR / "pipeline.log", encoding="utf-8")
    log_file.setFormatter(formatter)
    logger.addHandler(log_file)

    return logger