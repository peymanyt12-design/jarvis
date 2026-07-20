"""Theme loading utilities."""
from __future__ import annotations

from core.config import STYLES_DIR
from utils.logger import get_logger

log = get_logger(__name__)


def load_stylesheet(name: str = "dark.qss") -> str:
    path = STYLES_DIR / name
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        log.warning("Could not load stylesheet %s: %s", path, exc)
        return ""
