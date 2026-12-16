"""Logging to the console and to a rotating file (logs/app.log)."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"


def setup_logging(log_dir: Path, level: str = "INFO") -> None:
    root = logging.getLogger()
    if getattr(root, "_eka_configured", False):  # Streamlit reruns the script
        return
    log_dir.mkdir(parents=True, exist_ok=True)
    root.setLevel(level.upper())
    for handler in (
        logging.StreamHandler(),
        RotatingFileHandler(log_dir / "app.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"),
    ):
        handler.setFormatter(logging.Formatter(_FORMAT))
        root.addHandler(handler)
    # Quieten chatty libraries
    for noisy in ("httpx", "urllib3", "sentence_transformers", "faiss"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    root._eka_configured = True
