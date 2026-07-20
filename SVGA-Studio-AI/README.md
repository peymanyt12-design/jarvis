# SVGA Studio AI

A production-ready **desktop application framework** for building SVGA animations,
written in Python with **PySide6**. This milestone delivers the complete
application shell — modern dark UI, modular MVC architecture and all editor
panels. **AI features are intentionally not implemented yet.**

## Features (this milestone)

- PySide6 desktop app with a modern dark theme
- Modular, MVC-based architecture (models / views / controller + services)
- GPU-ready canvas (OpenGL viewport when available, raster fallback)
- Full editor layout:
  - Main window, menu bar, toolbar, status bar
  - Left **Layers** panel
  - Center **Canvas**
  - Right **Properties** panel
  - Bottom **Timeline** (transport + scrubber)
  - **Prompt** panel (captures text; AI disabled)
- Undo/redo command stack, signal bus, plugin loader — all wired and extensible

## Architecture

```
SVGA-Studio-AI/
├── app/          # QApplication subclass + bootstrap (entry)
├── core/         # controller, signal bus, config, command stack  (MVC "C")
├── models/       # pure data models: Project, Layer, Track, enums  (MVC "M")
├── ui/           # PySide6 views: window, panels, canvas           (MVC "V")
│   ├── panels/   #   layers, properties, timeline, prompt
│   ├── canvas/   #   central graphics canvas
│   └── widgets/  #   reusable widgets
├── animation/    # playback / animation engine
├── layers/       # layer management service
├── export/       # export manager + exporter interface (SVGA/PNG/GIF/MP4/JSON)
├── ai/           # AI provider contracts (NOT implemented yet)
├── plugins/      # plugin base + auto-discovery loader
├── utils/        # logging, theming
└── assets/       # styles (dark.qss), icons
```

Views never talk to each other directly — they communicate through the
`AppController` and a Qt `SignalBus`, which keeps the code modular and easy to
extend.

## Requirements

- Python 3.10+
- PySide6

## Install & Run

```bash
cd SVGA-Studio-AI
python -m venv .venv && source .venv/bin/activate   # optional
pip install -r requirements.txt
python main.py
```

## Extending

- **New exporter:** subclass `export.exporter.Exporter` and
  `ExportManager.register(...)`.
- **New tool/panel/menu:** add a `plugins/<name>.py` exposing a top-level
  `PLUGIN` (an instance of `plugins.plugin_base.Plugin`); it is auto-discovered
  at startup.
- **AI backend (future):** implement `ai.base.AIProvider`.

## Status

Framework only. Persistence, rendering, real export encoders and AI are the next
milestones — their interfaces already exist so they can be filled in without
restructuring.
