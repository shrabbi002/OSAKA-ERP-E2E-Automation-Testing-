"""Small shared helpers."""
import re
from datetime import datetime


def unique_code(prefix):
    """Unique code for data a test creates, e.g. AUTO-LINE-261226135501123."""
    return f"AUTO-{prefix}-{datetime.now():%y%m%d%H%M%S%f}"[:-3]


def slug(text, limit=60):
    return re.sub(r"[^A-Za-z0-9]+", "-", str(text)).strip("-")[:limit] or "item"


def xpath_text(text):
    """Quote any text safely for use inside an XPath expression."""
    if "'" not in text:
        return f"'{text}'"
    return "concat(" + ", \"'\", ".join(f"'{part}'" for part in text.split("'")) + ")"
