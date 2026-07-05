"""Small modal dialogs."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QSpinBox,
)

from svga_studio.core.model import Project


class ProjectSettingsDialog(QDialog):
    def __init__(self, project: Project, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Project Settings")
        form = QFormLayout(self)

        self.name = QLineEdit(project.name)
        self.width = QSpinBox(); self.width.setRange(1, 8192); self.width.setValue(project.width)
        self.height = QSpinBox(); self.height.setRange(1, 8192); self.height.setValue(project.height)
        self.fps = QSpinBox(); self.fps.setRange(1, 120); self.fps.setValue(project.fps)
        self.frames = QSpinBox(); self.frames.setRange(1, 100000); self.frames.setValue(project.frame_count)

        form.addRow("Name", self.name)
        form.addRow("Width", self.width)
        form.addRow("Height", self.height)
        form.addRow("FPS", self.fps)
        form.addRow("Frame count", self.frames)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def apply_to(self, project: Project) -> None:
        project.name = self.name.text() or "Untitled"
        project.width = self.width.value()
        project.height = self.height.value()
        project.fps = self.fps.value()
        project.frame_count = self.frames.value()
