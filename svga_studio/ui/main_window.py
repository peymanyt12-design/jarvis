"""Main application window: menus, toolbar, transport, docks and wiring."""
from __future__ import annotations

import os
from typing import Optional

from PIL import Image
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QColor, QKeySequence
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDockWidget,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from svga_studio.core.model import Layer, Project
from svga_studio.effects import particles
from svga_studio.io import exporters, importers
from svga_studio.io.project_io import load_project, save_project
from svga_studio.ui.controller import Studio
from svga_studio.ui.panels import LayersPanel, PropertiesPanel
from svga_studio.ui.preview import PreviewCanvas
from svga_studio.ui.timeline import TimelineWidget

IMPORT_FILTER = (
    "All supported (*.png *.jpg *.jpeg *.bmp *.tga *.gif *.webp *.apng "
    "*.mp4 *.mov *.webm *.mkv *.psd *.svga);;Images (*.png *.jpg *.jpeg *.bmp);;"
    "Animations (*.gif *.webp *.apng);;Video (*.mp4 *.mov *.webm *.mkv);;"
    "Photoshop (*.psd);;SVGA (*.svga);;All files (*)"
)


class MainWindow(QMainWindow):
    def __init__(self, studio: Optional[Studio] = None):
        super().__init__()
        self.studio = studio or Studio(Project())
        self.setWindowTitle("SVGA Frame Studio")
        self.resize(1400, 860)

        self.preview = PreviewCanvas(self.studio)
        self._build_central()
        self._build_docks()
        self._build_menu()
        self._build_toolbar()

        self._play_timer = QTimer(self)
        self._play_timer.timeout.connect(self._advance_frame)
        self._playing = False

        self.statusBar().showMessage("Ready")
        self.studio.status.connect(self.statusBar().showMessage)
        self.studio.frame_changed.connect(self._update_frame_label)
        self.studio.project_changed.connect(self._on_project_changed)
        self._refresh_all()

    # ------------------------------------------------------------------- layout
    def _build_central(self):
        central = QWidget(); central.setObjectName("Root")
        v = QVBoxLayout(central)
        v.setContentsMargins(6, 6, 6, 6)
        v.addWidget(self.preview, 1)
        v.addLayout(self._build_transport())
        self.timeline = TimelineWidget(self.studio)
        v.addWidget(self.timeline)
        self.setCentralWidget(central)

    def _build_transport(self):
        row = QHBoxLayout()
        self.btn_first = QPushButton("⏮")
        self.btn_play = QPushButton("▶"); self.btn_play.setObjectName("accent")
        self.btn_last = QPushButton("⏭")
        self.btn_prev = QPushButton("◀|")
        self.btn_next = QPushButton("|▶")
        self.btn_first.clicked.connect(lambda: self.studio.set_frame(0))
        self.btn_last.clicked.connect(lambda: self.studio.set_frame(self.studio.frame_count - 1))
        self.btn_prev.clicked.connect(lambda: self.studio.set_frame(self.studio.current_frame - 1))
        self.btn_next.clicked.connect(lambda: self.studio.set_frame(self.studio.current_frame + 1))
        self.btn_play.clicked.connect(self.toggle_play)
        for b in (self.btn_first, self.btn_prev, self.btn_play, self.btn_next, self.btn_last):
            row.addWidget(b)

        self.frame_slider = QSlider(Qt.Horizontal)
        self.frame_slider.setRange(0, max(0, self.studio.frame_count - 1))
        self.frame_slider.valueChanged.connect(self.studio.set_frame)
        self.studio.frame_changed.connect(self._sync_slider)
        row.addWidget(self.frame_slider, 1)

        self.frame_label = QLabel("0 / 0")
        row.addWidget(self.frame_label)

        row.addWidget(QLabel("BG:"))
        self.bg_combo = QComboBox()
        self.bg_combo.addItems(["Transparent (checker)", "Solid color", "Project background"])
        self.bg_combo.currentIndexChanged.connect(self._on_bg_mode)
        row.addWidget(self.bg_combo)
        self.bg_color_btn = QPushButton("Pick")
        self.bg_color_btn.clicked.connect(self._pick_bg_color)
        row.addWidget(self.bg_color_btn)

        fit = QPushButton("Fit"); fit.clicked.connect(self.preview.fit)
        row.addWidget(fit)
        return row

    def _build_docks(self):
        left = QDockWidget("Layers", self)
        left.setWidget(LayersPanel(self.studio))
        left.setFeatures(QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable)
        self.addDockWidget(Qt.LeftDockWidgetArea, left)

        right = QDockWidget("Properties", self)
        right.setWidget(PropertiesPanel(self.studio))
        right.setFeatures(QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable)
        self.addDockWidget(Qt.RightDockWidgetArea, right)

    def _build_menu(self):
        mb = self.menuBar()
        m_file = mb.addMenu("&File")
        self._action(m_file, "New Project", self.new_project, "Ctrl+N")
        self._action(m_file, "Open Project…", self.open_project, "Ctrl+O")
        self._action(m_file, "Save Project", self.save_project, "Ctrl+S")
        self._action(m_file, "Save Project As…", self.save_project_as, "Ctrl+Shift+S")
        m_file.addSeparator()
        self._action(m_file, "Import Media…", self.import_media, "Ctrl+I")
        m_file.addSeparator()
        m_export = m_file.addMenu("Export")
        self._action(m_export, "SVGA v2 (.svga)…", self.export_svga)
        self._action(m_export, "PNG Sequence…", self.export_png_seq)
        self._action(m_export, "Animated GIF…", self.export_gif)
        self._action(m_export, "MP4 Video…", self.export_mp4)
        self._action(m_export, "WebM Video…", self.export_webm)
        m_file.addSeparator()
        self._action(m_file, "Quit", self.close, "Ctrl+Q")

        m_edit = mb.addMenu("&Edit")
        self.act_undo = self._action(m_edit, "Undo", self.studio.undo, "Ctrl+Z")
        self.act_redo = self._action(m_edit, "Redo", self.studio.redo, "Ctrl+Y")
        m_edit.addSeparator()
        self._action(m_edit, "Project Settings…", self.project_settings)

        m_fx = mb.addMenu("&Effects")
        m_particles = m_fx.addMenu("Add Particle System")
        for preset in sorted(particles.PRESETS.keys()):
            act = QAction(preset.title(), self)
            act.triggered.connect(lambda _=False, p=preset: self.add_particles(p))
            m_particles.addAction(act)

        m_ai = mb.addMenu("&AI")
        self._action(m_ai, "Add Effects from Prompt…", self.ai_prompt_effects, "Ctrl+P")
        self._action(m_ai, "Separate Selected Layer into Sub-layers", self.ai_separate)

    def _build_toolbar(self):
        tb = self.addToolBar("Main")
        tb.setMovable(False)
        self._tb_action(tb, "Import", self.import_media)
        self._tb_action(tb, "Export SVGA", self.export_svga)
        tb.addSeparator()
        self._tb_action(tb, "Undo", self.studio.undo)
        self._tb_action(tb, "Redo", self.studio.redo)

    def _action(self, menu, text, slot, shortcut=None) -> QAction:
        act = QAction(text, self)
        if shortcut:
            act.setShortcut(QKeySequence(shortcut))
        act.triggered.connect(slot)
        menu.addAction(act)
        return act

    def _tb_action(self, tb, text, slot):
        act = QAction(text, self); act.triggered.connect(slot); tb.addAction(act)

    # ---------------------------------------------------------------- transport
    def toggle_play(self):
        self._playing = not self._playing
        if self._playing:
            interval = int(1000 / max(1, self.studio.project.fps))
            self._play_timer.start(interval)
            self.btn_play.setText("⏸")
        else:
            self._play_timer.stop()
            self.btn_play.setText("▶")

    def _advance_frame(self):
        nxt = self.studio.current_frame + 1
        if nxt >= self.studio.frame_count:
            if self.studio.project.loop:
                nxt = 0
            else:
                self.toggle_play()
                return
        self.studio.set_frame(nxt)

    def _sync_slider(self, frame):
        self.frame_slider.blockSignals(True)
        self.frame_slider.setValue(frame)
        self.frame_slider.blockSignals(False)

    def _update_frame_label(self, frame):
        self.frame_label.setText(f"{frame} / {max(0, self.studio.frame_count - 1)}")

    def _on_project_changed(self):
        self.frame_slider.setRange(0, max(0, self.studio.frame_count - 1))
        self._update_frame_label(self.studio.current_frame)
        self.setWindowTitle(
            f"SVGA Frame Studio — {self.studio.project.name}"
            + (f"  [{os.path.basename(self.studio.project.path)}]" if self.studio.project.path else "")
        )

    def _refresh_all(self):
        self._on_project_changed()
        self.preview.refresh()
        self.preview.fit()

    # ------------------------------------------------------------------ bg mode
    def _on_bg_mode(self, index):
        self.preview.set_background_mode(["checker", "solid", "project"][index])

    def _pick_bg_color(self):
        color = QColorDialog.getColor(QColor(20, 20, 26), self, "Background color")
        if color.isValid():
            self.preview.set_solid_color(color)
            self.bg_combo.setCurrentIndex(1)

    # -------------------------------------------------------------------- files
    def new_project(self):
        self.studio.load_project(Project())
        self._refresh_all()

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open Project", "", "SFS Project (*.sfsproj)")
        if path:
            self.studio.load_project(load_project(path))
            self._refresh_all()

    def save_project(self):
        if not self.studio.project.path:
            return self.save_project_as()
        save_project(self.studio.project, self.studio.project.path)
        self.statusBar().showMessage(f"Saved {self.studio.project.path}")

    def save_project_as(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Project", "project.sfsproj", "SFS Project (*.sfsproj)")
        if path:
            save_project(self.studio.project, path)
            self._on_project_changed()
            self.statusBar().showMessage(f"Saved {path}")

    def import_media(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Import Media", "", IMPORT_FILTER)
        if not paths:
            return
        if len(paths) > 1 and all(
            os.path.splitext(p)[1].lower() in importers.STATIC_EXTS for p in paths
        ):
            # Treat multiple still images as an image sequence.
            self.studio.snapshot()
            layer, fps, count = importers.import_image_sequence(paths, self.studio.project.fps)
            self._place_layer(layer)
            self.studio.project.fps = int(fps)
            self.studio.project.frame_count = max(self.studio.project.frame_count, count)
            self.studio.commit()
            return
        for path in paths:
            self._import_single(path)

    def _import_single(self, path: str):
        try:
            result = importers.import_path(path)
        except Exception as exc:  # pragma: no cover - UI feedback path
            QMessageBox.critical(self, "Import failed", f"{os.path.basename(path)}:\n{exc}")
            return
        self.studio.snapshot()
        if isinstance(result, Project):
            self.studio.load_project(result)
            self._refresh_all()
            return
        if isinstance(result, tuple):
            layer, fps, count = result
            self._place_layer(layer)
            self.studio.project.fps = int(fps) or self.studio.project.fps
            self.studio.project.frame_count = max(self.studio.project.frame_count, count)
        else:
            self._place_layer(result)
        self.studio.commit()

    def _place_layer(self, layer: Layer):
        # Centre new still layers on the canvas.
        if not layer.frame_images:
            layer.tracks["x"].default = self.studio.project.width / 2.0
            layer.tracks["y"].default = self.studio.project.height / 2.0
        self.studio.project.add_layer(layer)
        self.studio.select_layer(layer.layer_id)

    # ------------------------------------------------------------------ exports
    def _progress(self, done, total):
        self.statusBar().showMessage(f"Exporting… {done}/{total}")

    def export_svga(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export SVGA", "animation.svga", "SVGA v2 (*.svga)")
        if not path:
            return
        exporters.export_svga(self.studio.project, path)
        QMessageBox.information(self, "Export complete", f"Real SVGA v2 file written:\n{path}")

    def export_png_seq(self):
        out = QFileDialog.getExistingDirectory(self, "Export PNG Sequence to folder")
        if out:
            paths = exporters.export_png_sequence(self.studio.project, out, self._progress)
            self.statusBar().showMessage(f"Exported {len(paths)} PNG frames to {out}")

    def export_gif(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export GIF", "animation.gif", "GIF (*.gif)")
        if path:
            exporters.export_gif(self.studio.project, path, self._progress)
            self.statusBar().showMessage(f"Exported {path}")

    def export_mp4(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export MP4", "animation.mp4", "MP4 (*.mp4)")
        if path:
            exporters.export_mp4(self.studio.project, path, self._progress)
            self.statusBar().showMessage(f"Exported {path}")

    def export_webm(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export WebM", "animation.webm", "WebM (*.webm)")
        if path:
            exporters.export_webm(self.studio.project, path, self._progress)
            self.statusBar().showMessage(f"Exported {path}")

    # ----------------------------------------------------------------- fx / ai
    def add_particles(self, preset: str):
        self.studio.snapshot()
        layer = particles.generate_particle_layer(
            preset,
            self.studio.project.width,
            self.studio.project.height,
            self.studio.project.frame_count,
            self.studio.project.fps,
        )
        self.studio.project.add_layer(layer)
        self.studio.select_layer(layer.layer_id)
        self.studio.commit()

    def ai_prompt_effects(self):
        from svga_studio.ai.prompt_effects import apply_prompt
        from svga_studio.ui.dialogs import PromptEffectDialog

        dlg = PromptEffectDialog(self)
        if not dlg.exec():
            return
        prompt = dlg.text()
        if not prompt:
            return
        self.studio.snapshot()
        try:
            plan, log = apply_prompt(
                self.studio.project, prompt, self.studio.selected_layer
            )
        except Exception as exc:  # pragma: no cover - UI feedback path
            self.studio.undo()
            QMessageBox.critical(self, "Prompt effects failed", str(exc))
            return
        if not log:
            QMessageBox.information(
                self, "AI Prompt",
                "Couldn't match any known effect in that prompt.\n"
                "Try words like: glow, pulse, snow, fire, golden, neon, rotate.",
            )
            return
        self.studio.commit()
        self.statusBar().showMessage(
            f"AI ({plan.source}) applied: " + "; ".join(log)
        )

    def ai_separate(self):
        layer = self.studio.selected_layer
        if not layer:
            QMessageBox.information(self, "AI Separate", "Select a layer first.")
            return
        import io as _io

        from svga_studio.ai.layer_separation import separate
        img = Image.open(_io.BytesIO(layer.image_bytes))
        sub_layers = separate(img)
        if not sub_layers:
            QMessageBox.information(self, "AI Separate", "No sub-layers detected.")
            return
        self.studio.snapshot()
        idx = next((i for i, l in enumerate(self.studio.project.layers)
                    if l.layer_id == layer.layer_id), None)
        self.studio.project.remove_layer(layer.layer_id)
        for j, sub in enumerate(sub_layers):
            sub.tracks["x"].default = 0.0
            sub.tracks["y"].default = 0.0
            sub.tracks["anchor_x"].default = 0.0
            sub.tracks["anchor_y"].default = 0.0
            self.studio.project.add_layer(sub, None if idx is None else idx + j)
        self.studio.commit()
        self.statusBar().showMessage(
            f"AI separated into {len(sub_layers)} layers: "
            + ", ".join(l.name for l in sub_layers)
        )

    def project_settings(self):
        from svga_studio.ui.dialogs import ProjectSettingsDialog
        dlg = ProjectSettingsDialog(self.studio.project, self)
        if dlg.exec():
            self.studio.snapshot()
            dlg.apply_to(self.studio.project)
            self.studio.commit()
            self._refresh_all()
