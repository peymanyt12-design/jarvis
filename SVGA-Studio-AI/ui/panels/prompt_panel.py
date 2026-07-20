"""Prompt panel.

Collects a natural-language prompt and emits it on the signal bus. AI handling is
intentionally not implemented in this build; submitting shows a status message.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

if TYPE_CHECKING:
    from core.app_controller import AppController


class PromptPanel(QWidget):
    def __init__(self, controller: "AppController") -> None:
        super().__init__()
        self._c = controller

        heading = QLabel("AI PROMPT")
        heading.setObjectName("PanelHeading")

        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText(
            "Describe an effect or animation… (AI is disabled in this build)"
        )
        self.editor.setFixedHeight(80)

        self.submit = QPushButton("Generate")
        self.submit.setObjectName("Primary")
        self.submit.clicked.connect(self._submit)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.submit)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(heading)
        layout.addWidget(self.editor)
        layout.addLayout(row)

    def _submit(self) -> None:
        text = self.editor.toPlainText().strip()
        if not text:
            return
        self._c.bus.prompt_submitted.emit(text)
        self._c.status("AI is not enabled in this build — prompt captured only.")
