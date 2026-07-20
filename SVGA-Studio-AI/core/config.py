"""Application-wide configuration and constants.

Central place for names, sizes and default values so the rest of the code base
never hard-codes magic strings/numbers.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

APP_NAME = "SVGA Studio AI"
APP_ORG = "SVGA Studio"
APP_VERSION = "0.1.0"

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
STYLES_DIR = ASSETS_DIR / "styles"
ICONS_DIR = ASSETS_DIR / "icons"
PLUGINS_DIR = ROOT_DIR / "plugins"


@dataclass(frozen=True)
class CanvasDefaults:
    width: int = 750
    height: int = 750
    background: str = "#1b1b1f"


@dataclass(frozen=True)
class TimelineDefaults:
    fps: int = 24
    frame_count: int = 48
    loop: bool = True


@dataclass(frozen=True)
class UIDefaults:
    window_width: int = 1440
    window_height: int = 900
    left_panel_width: int = 260
    right_panel_width: int = 300
    timeline_height: int = 200
    recent_files: list[str] = field(default_factory=list)


CANVAS = CanvasDefaults()
TIMELINE = TimelineDefaults()
UI = UIDefaults()
