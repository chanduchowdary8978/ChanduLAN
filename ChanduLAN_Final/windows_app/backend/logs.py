import logging, os
from logging.handlers import RotatingFileHandler
from pathlib import Path

log = logging.getLogger("chandulan")


def log_dir():
    return Path(os.getenv("LOCALAPPDATA", Path.home())) / "ChanduLAN" / "logs"


def setup_logging(folder=None):
    folder = Path(folder or log_dir())
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(folder / "server.log", maxBytes=1_000_000,
                                  backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    for name in ("chandulan", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.setLevel(logging.INFO)
        logger.addHandler(handler)
    return handler
