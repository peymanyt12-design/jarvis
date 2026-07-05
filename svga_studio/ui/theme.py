"""Dark theme inspired by After Effects / Figma / Photoshop."""
from __future__ import annotations

BG0 = "#1a1b1e"
BG1 = "#232428"
BG2 = "#2c2e33"
BG3 = "#35373d"
ACCENT = "#4c8dff"
ACCENT_DIM = "#3a6bc4"
TEXT = "#e6e6e8"
TEXT_DIM = "#9a9ba0"
BORDER = "#3a3c42"

STYLESHEET = f"""
* {{
    color: {TEXT};
    font-family: "Segoe UI", "Inter", "Roboto", sans-serif;
    font-size: 13px;
}}
QMainWindow, QWidget#Root {{ background: {BG0}; }}
QWidget {{ background: {BG1}; }}
QMenuBar {{ background: {BG0}; border-bottom: 1px solid {BORDER}; }}
QMenuBar::item:selected {{ background: {BG2}; }}
QMenu {{ background: {BG1}; border: 1px solid {BORDER}; }}
QMenu::item:selected {{ background: {ACCENT_DIM}; }}
QToolBar {{ background: {BG0}; border: none; spacing: 6px; padding: 4px; }}
QGroupBox {{
    border: 1px solid {BORDER}; border-radius: 6px; margin-top: 14px;
    padding-top: 8px; background: {BG1};
}}
QGroupBox::title {{
    subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {TEXT_DIM};
}}
QPushButton {{
    background: {BG3}; border: 1px solid {BORDER}; border-radius: 5px;
    padding: 6px 12px;
}}
QPushButton:hover {{ background: {ACCENT_DIM}; border-color: {ACCENT}; }}
QPushButton:pressed {{ background: {ACCENT}; }}
QPushButton#accent {{ background: {ACCENT_DIM}; border-color: {ACCENT}; }}
QPushButton#accent:hover {{ background: {ACCENT}; }}
QListWidget, QTreeWidget, QTableWidget {{
    background: {BG1}; border: 1px solid {BORDER}; border-radius: 6px;
    outline: none;
}}
QListWidget::item {{ padding: 6px; border-radius: 4px; }}
QListWidget::item:selected {{ background: {ACCENT_DIM}; }}
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {{
    background: {BG2}; border: 1px solid {BORDER}; border-radius: 5px;
    padding: 4px 6px; selection-background-color: {ACCENT};
}}
QComboBox QAbstractItemView {{ background: {BG2}; selection-background-color: {ACCENT_DIM}; }}
QSlider::groove:horizontal {{ height: 4px; background: {BG3}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: {ACCENT}; width: 14px; margin: -6px 0; border-radius: 7px;
}}
QLabel#heading {{ color: {TEXT_DIM}; font-weight: 600; letter-spacing: 1px; }}
QScrollBar:vertical {{ background: {BG0}; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {BG3}; border-radius: 6px; min-height: 24px; }}
QScrollBar:horizontal {{ background: {BG0}; height: 12px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {BG3}; border-radius: 6px; min-width: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QStatusBar {{ background: {BG0}; color: {TEXT_DIM}; border-top: 1px solid {BORDER}; }}
QToolTip {{ background: {BG2}; color: {TEXT}; border: 1px solid {BORDER}; }}
"""
