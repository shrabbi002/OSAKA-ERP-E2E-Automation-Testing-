"""Timestamped logging to /logs (one file per run and process) and to pytest."""
import logging
import os

from config import settings


def setup(run_id):
    settings.LOGS_DIR.mkdir(exist_ok=True)
    worker = os.getenv("PYTEST_XDIST_WORKER", "")
    name = f"run_{run_id}{'_' + worker if worker else ''}.log"
    handler = logging.FileHandler(settings.LOGS_DIR / name, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s | %(message)s"))
    root = logging.getLogger("osaka")
    root.setLevel(logging.INFO)
    root.handlers = [handler]


def get(name):
    return logging.getLogger(f"osaka.{name}")
