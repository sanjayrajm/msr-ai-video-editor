"""Privacy-conscious rotating application logs."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if any(getattr(handler, "_msr_handler", False) for handler in root.handlers):
        return
    handler = RotatingFileHandler(
        log_dir / "application.log", maxBytes=2_000_000, backupCount=5, encoding="utf-8"
    )
    handler._msr_handler = True
    handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    ))
    root.addHandler(handler)
