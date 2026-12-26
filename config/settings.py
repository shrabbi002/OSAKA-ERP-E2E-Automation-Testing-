"""All configuration. Values come from environment variables, then from .env."""
import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

ALLOWED_ENVIRONMENTS = {"UAT", "STAGING", "STUB"}
ROLES = {
    "factory_manager": "Factory Manager",
    "store_manager": "Store Manager",
    "line_in_charge": "Line In-Charge",
    "section_in_charge": "SMT/Injection Section In-Charge",
    "refining_dept": "Refining Dept",
    "md_sir": "MD Sir",
    "admin": "Admin",
}


class ConfigError(RuntimeError):
    """The suite is not configured, or is pointed at a forbidden target."""


@dataclass(frozen=True)
class User:
    username: str
    password: str
    role: str

    def __repr__(self):  # keep the password out of logs and tracebacks
        return f"User({self.username!r}, role={self.role!r})"


def _get(name, default=""):
    return os.getenv(name, default).strip()


def _flag(name, default):
    return _get(name, default).lower() in {"1", "true", "yes", "on"}


BASE_URL = _get("BASE_URL").rstrip("/")
ENVIRONMENT = _get("ENVIRONMENT", "UAT").upper()
LIVE_HOSTS = {h.strip().lower() for h in _get("LIVE_HOSTS").split(",") if h.strip()}
LOGIN_PATH = _get("LOGIN_PATH", "/")
APP_VERSION = _get("APP_VERSION", "not recorded")

BROWSER = _get("BROWSER", "chrome").lower()
HEADLESS = _flag("HEADLESS", "false")
WINDOW_SIZE = _get("WINDOW_SIZE", "1440,900")
TIMEOUT = float(_get("TIMEOUT", "15"))
PAGE_LOAD_TIMEOUT = float(_get("PAGE_LOAD_TIMEOUT", "45"))

EMBED_SCREENSHOTS = _flag("EMBED_SCREENSHOTS", "true")
REPORTS_DIR = (ROOT / _get("REPORTS_DIR", "reports")).resolve()
LOGS_DIR = ROOT / "logs"
DATA_DIR = ROOT / "data"


def login_url():
    return urljoin(BASE_URL + "/", LOGIN_PATH.lstrip("/"))


def host_of(url):
    return (urlparse(url).hostname or "").lower()


def assert_not_live(url):
    host = host_of(url)
    if host in LIVE_HOSTS:
        raise ConfigError(f"REFUSED: {host} is listed in LIVE_HOSTS. This suite never runs against Live.")


def validate():
    """Raise ConfigError unless the suite points at an allowed, complete target."""
    if not BASE_URL:
        raise ConfigError("BASE_URL is empty. Copy config/.env.example to .env and set the UAT URL.")
    if not re.match(r"^https?://[^/\s]+", BASE_URL):
        raise ConfigError(f"BASE_URL is not a valid http(s) URL: {BASE_URL!r}")
    if ENVIRONMENT not in ALLOWED_ENVIRONMENTS:
        raise ConfigError(f"ENVIRONMENT={ENVIRONMENT!r} is refused. Use UAT or STAGING; never Live.")
    if ENVIRONMENT == "STUB" and host_of(BASE_URL) not in {"127.0.0.1", "localhost"}:
        raise ConfigError("ENVIRONMENT=STUB is only for the local self-check stub.")
    assert_not_live(BASE_URL)
    if user() is None:
        raise ConfigError("OSAKA_USER / OSAKA_PASS are empty. Set them in .env.")


def user(role=None):
    """Credentials for a role key from ROLES, or the default user. None if not set."""
    suffix = f"_{role.upper()}" if role else ""
    name, password = _get(f"OSAKA_USER{suffix}"), os.getenv(f"OSAKA_PASS{suffix}", "")
    if not name or not password:
        return None
    return User(name, password, ROLES[role] if role else _get("OSAKA_ROLE", "Default user"))
