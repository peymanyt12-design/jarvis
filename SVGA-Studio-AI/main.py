#!/usr/bin/env python3
"""Entry point for SVGA Studio AI.

Run with:  python main.py
"""
from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project root (this file's directory) is importable so the top-level
# packages (app, core, ui, …) resolve regardless of the current directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.bootstrap import run  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(run())
