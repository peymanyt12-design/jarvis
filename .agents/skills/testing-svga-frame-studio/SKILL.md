---
name: testing-svga-frame-studio
description: Test SVGA Frame Studio end-to-end. Use when verifying the desktop app's import/animate/preview/export flow, and especially to prove exported .svga files are real SVGA v2 (not renamed zip/JSON).
---

# Testing SVGA Frame Studio

Native PySide6 desktop app that authors real SVGA v2 animations. The single most
important thing to prove is that **exports are genuine SVGA v2**, since the whole
point is compatibility with real SVGA players.

## Setup / launch

```bash
pip install -r requirements.txt        # PySide6, protobuf, pillow, numpy, opencv, imageio
python -m svga_studio                   # GUI on the live display (DISPLAY=:0, xcb)
QT_QPA_PLATFORM=offscreen python -m svga_studio   # headless smoke (import-only sanity)
PYTHONPATH=. pytest -q                   # unit tests
ruff check .                             # lint
```

Maximize the window before recording:
`sudo apt-get install -y wmctrl; wmctrl -r "SVGA Frame Studio" -b add,maximized_vert,maximized_horz`

No secrets/credentials needed — it's a fully local desktop app.

## Primary E2E flow (GUI)
1. `File → Import Media` (Ctrl+I). The native file dialog needs a full path typed
   into "File name" then Enter (typing the path once may not dismiss it — press
   Enter/Open a second time). Prepare a test PNG beforehand (e.g. a transparent
   badge) with PIL.
2. Select the layer, pick a preset in the **Animation Preset** dropdown (e.g.
   `pulse`, `floating`), optionally bump **Intensity**, click **Apply Animation**.
   Keyframe diamonds should appear across the layer's timeline row.
3. Scrub the timeline ruler to a mid frame; the Properties panel Scale/opacity
   should change and the canvas image should visibly change (proves preview works).
4. `File → Export → SVGA v2 (.svga)…`, type an output path, Save. Expect an
   "Export complete — Real SVGA v2 file written" dialog.

## Adversarial verification of the export (do NOT trust the dialog)
Decode the file independently at the byte + protobuf level:

```python
import zlib
from svga_studio.core.proto import svga_pb2
raw = open('/tmp/exported.svga','rb').read()
assert raw[0] == 0x78          # zlib magic; NOT b'PK' (zip), NOT b'{' (JSON)
m = svga_pb2.MovieEntity(); m.ParseFromString(zlib.decompress(raw))
assert m.version == '2.0.0' and m.params.frames > 0 and len(m.sprites) >= 1
# Prove animation was baked: transform scale (frame.transform.a) varies across frames.
sx = [f.transform.a for f in m.sprites[0].frames if f.HasField('transform')]
assert max(sx) - min(sx) > 0.05
```

Then re-render the exported file with the app's own decoder+renderer to confirm it
plays back (badge visible, frames differ):

```python
from svga_studio.core.svga.decoder import read_movie
from svga_studio.render.renderer import MovieRenderer
mv = read_movie('/tmp/exported.svga'); r = MovieRenderer(mv)
r.render_frame(0); r.render_frame(mv.frames//2)
```

### Why this is the right test
A broken/fake exporter (renamed zip or JSON) starts with `PK`/`{` and fails the
protobuf parse — the raw-byte check can't be spoofed by the UI. If animation baking
regressed, `transform.a` would be constant across all frames even though the file
is a valid SVGA. If both pass, the file is a real, animated SVGA v2.

## Gotchas
- Empty canvas shows a checkerboard (transparent), not a placeholder string — that's
  expected with no layers.
- If the GUI won't start on the box, ensure Qt xcb libs are installed (libegl1,
  libxkbcommon0, libxcb-* — see the repo blueprint). `platformName()` should be `xcb`.
