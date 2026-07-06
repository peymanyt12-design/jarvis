"""Small modal dialogs."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
    QVBoxLayout,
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


class PromptEffectDialog(QDialog):
    """Type a natural-language prompt; the app applies real effects from it."""

    EXAMPLES = (
        "floating with a golden glow\n"
        "altın parçacıklar ve nabız gibi atan bir efekt\n"
        "snow, gentle rotation and a blue neon\n"
        "ateş parçacıkları ve titreşim"
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Effects from Prompt")
        self.setMinimumWidth(440)
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Describe the effect you want (English or Türkçe):"))
        self.prompt = QPlainTextEdit()
        self.prompt.setPlaceholderText(self.EXAMPLES)
        self.prompt.setMinimumHeight(90)
        v.addWidget(self.prompt)
        hint = QLabel(
            "Understands: particles (sparkles/snow/rain/fire/smoke/magic/golden/"
            "energy/lightning), motion (float/pulse/breathing/shake/rotate/swing/"
            "blink/wave/shine) and glow/shadow/neon/tint with colours."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#8a8c94;font-size:11px;")
        v.addWidget(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Apply")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        v.addWidget(buttons)

    def text(self) -> str:
        return self.prompt.toPlainText().strip()


class PromptEditDialog(QDialog):
    """Type an instruction; the app edits the frame's artwork (recolor/restyle)."""

    EXAMPLES = (
        "make the frame gold\n"
        "turn the blue glow into purple\n"
        "çerçeveyi altın yap\n"
        "make everything cyberpunk\n"
        "add sakura petals"
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Frame with Prompt")
        self.setMinimumWidth(440)
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Describe how to change the selected frame (EN / Türkçe):"))
        self.prompt = QPlainTextEdit()
        self.prompt.setPlaceholderText(self.EXAMPLES)
        self.prompt.setMinimumHeight(90)
        v.addWidget(self.prompt)
        hint = QLabel(
            "Uses Gemini image editing when a key is set (restyle, replace, add "
            "objects). Without it, deterministic recolouring runs (e.g. "
            "\"make it gold\", \"blue -> purple\"). The original stays revertible."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#8a8c94;font-size:11px;")
        v.addWidget(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Apply")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        v.addWidget(buttons)

    def text(self) -> str:
        return self.prompt.toPlainText().strip()
