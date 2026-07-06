"""Prompt-driven effects: type a sentence, get real effects applied.

The user writes a natural-language prompt (English or Turkish) such as
``"altın parçacıklar ve nabız gibi parlayan bir glow"`` and this module turns it
into concrete, *real* edits on the project: particle systems, motion presets
(keyframes) and baked appearance effects (glow/shadow/neon/tint).

Two interpretation paths:

* If an ``OPENAI_API_KEY`` is present the prompt is sent to an LLM that returns a
  structured plan constrained to the effects this app actually supports.
* Otherwise (and as a guaranteed fallback if the API call fails) a deterministic
  bilingual keyword interpreter is used. This path needs no network and is what
  the unit tests exercise, so the feature always works.

Either way the *application* of the plan is identical and produces genuine SVGA
output — nothing here is a mock.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from svga_studio.core.model import Layer, Project
from svga_studio.effects import appearance, motion, particles

RGB = Tuple[int, int, int]

# ---------------------------------------------------------------- vocabularies
# Each entry maps a canonical effect name to the substrings (EN + TR) that
# should trigger it. Matching is done on a lowered, accent-normalised prompt.

PARTICLE_WORDS = {
    "sparkles": ["sparkle", "glitter", "parilti", "isilti", "piril"],
    "snow": ["snow", "kar"],
    "rain": ["rain", "yagmur"],
    "fire": ["fire", "flame", "ates", "alev"],
    "smoke": ["smoke", "duman"],
    "magic": ["magic", "sihir", "buyu"],
    "golden": ["gold", "golden", "altin"],
    "energy": ["energy particle", "enerji parca", "enerji parçac", "energy spark"],
    "lightning": ["lightning", "thunder", "simsek", "yildirim"],
    "floating": ["bokeh", "floating particle", "ucusan parca"],
}

MOTION_WORDS = {
    "floating": ["float", "floating", "suzul", "havada", "suzulme", "yuzme"],
    "pulse": ["pulse", "pulsing", "nabiz", "atim"],
    "breathing": ["breath", "breathing", "nefes"],
    "shake": ["shake", "titre", "sarsil", "titresim"],
    "rotate": ["rotate", "rotation", "spin", "don", "dondur", "donme", "cevir"],
    "swing": ["swing", "salla", "sarkac"],
    "blink": ["blink", "yanip son", "goz kirp"],
    "wave": ["wave", "dalga"],
    "border_movement": ["orbit", "border move", "yorunge", "kenar hareket"],
    "energy_flow": ["energy flow", "enerji akis"],
    "shine": ["shine", "shining", "parla", "parlama", "isilda", "shimmer"],
}

APPEARANCE_WORDS = {
    "glow": ["glow", "glowing", "hale", "isima", "aydinlat", "ışıma"],
    "shadow": ["shadow", "golge"],
    "neon": ["neon"],
}

COLOR_WORDS = {
    "gold": (255, 205, 90), "altin": (255, 205, 90),
    "red": (255, 70, 70), "kirmizi": (255, 70, 70),
    "blue": (70, 140, 255), "mavi": (70, 140, 255),
    "green": (80, 220, 120), "yesil": (80, 220, 120),
    "purple": (190, 120, 255), "mor": (190, 120, 255),
    "pink": (255, 120, 200), "pembe": (255, 120, 200),
    "white": (255, 255, 255), "beyaz": (255, 255, 255),
    "cyan": (60, 200, 255), "turkuaz": (60, 200, 255),
    "orange": (255, 150, 40), "turuncu": (255, 150, 40),
    "yellow": (255, 235, 90), "sari": (255, 235, 90),
}

STRONG_WORDS = ["strong", "intense", "heavy", "guclu", "yogun", "cok", "aşırı", "asiri"]
SUBTLE_WORDS = ["subtle", "slight", "light", "gentle", "hafif", "az", "yavas"]

_TR_MAP = str.maketrans("çğıöşüâî", "cgiosuai")


def _normalise(text: str) -> str:
    return text.lower().translate(_TR_MAP)


@dataclass
class AppearanceAction:
    kind: str                      # glow | shadow | neon | tint
    color: Optional[RGB] = None


@dataclass
class PromptPlan:
    particles: List[str] = field(default_factory=list)
    motions: List[str] = field(default_factory=list)
    appearance: List[AppearanceAction] = field(default_factory=list)
    intensity: float = 1.0
    loop: Optional[bool] = None
    source: str = "keyword"        # "keyword" or "llm"


# --------------------------------------------------------------- interpretation
def interpret_prompt(prompt: str) -> PromptPlan:
    """Deterministic bilingual keyword interpreter (no network)."""
    text = _normalise(prompt)
    plan = PromptPlan()

    plan.intensity = 1.0
    if any(w in text for w in STRONG_WORDS):
        plan.intensity = 2.0
    elif any(w in text for w in SUBTLE_WORDS):
        plan.intensity = 0.6

    color = _find_color(text)

    for name, words in PARTICLE_WORDS.items():
        if any(w in text for w in words) and name not in plan.particles:
            plan.particles.append(name)

    for name, words in MOTION_WORDS.items():
        if any(w in text for w in words) and name not in plan.motions:
            plan.motions.append(name)

    for kind, words in APPEARANCE_WORDS.items():
        if any(w in text for w in words):
            plan.appearance.append(AppearanceAction(kind=kind, color=color))

    # A colour word with no glow/neon/shadow request → tint the layer.
    if color is not None and not any(a.kind in ("glow", "neon") for a in plan.appearance):
        if any(w in text for w in ["tint", "color", "colour", "renk", "renklen", "boya"]):
            plan.appearance.append(AppearanceAction(kind="tint", color=color))

    if any(w in text for w in ["loop", "infinite", "dongu", "sonsuz", "surekli"]):
        plan.loop = True

    return plan


def _find_color(text: str) -> Optional[RGB]:
    for word, rgb in COLOR_WORDS.items():
        if re.search(r"\b" + re.escape(word), text):
            return rgb
    return None


# ------------------------------------------------------------------------- LLM
_LLM_SYSTEM = (
    "You convert a short user request into effects for an SVGA animation tool. "
    "Respond ONLY with compact JSON of the form "
    '{"particles":[],"motions":[],"appearance":[{"kind":"glow","color":[r,g,b]}],'
    '"intensity":1.0,"loop":null}. '
    "particles must be a subset of: " + ", ".join(PARTICLE_WORDS) + ". "
    "motions must be a subset of: " + ", ".join(MOTION_WORDS) + ". "
    "appearance kind must be one of glow, shadow, neon, tint. "
    "intensity is a float around 0.5-2.0. Do not invent other names."
)


def _llm_plan(prompt: str, *, timeout: float = 20.0) -> Optional[PromptPlan]:
    """Try Gemini first (if a key is set), then OpenAI. Returns None if neither
    is configured or the call fails (caller then falls back to keywords)."""
    if os.environ.get("GEMINI_API_KEY"):
        plan = _gemini_plan(prompt, timeout=timeout)
        if plan is not None:
            return plan
    if os.environ.get("OPENAI_API_KEY"):
        return _openai_plan(prompt, timeout=timeout)
    return None


def _gemini_plan(prompt: str, *, timeout: float = 20.0) -> Optional[PromptPlan]:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None
    model = os.environ.get("SVGA_GEMINI_MODEL", "gemini-2.5-flash")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        f"?key={api_key}"
    )
    body = json.dumps({
        "systemInstruction": {"parts": [{"text": _LLM_SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }).encode()
    req = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read())
        content = payload["candidates"][0]["content"]["parts"][0]["text"]
        data = json.loads(content)
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError, OSError):
        return None
    plan = _plan_from_json(data)
    plan.source = "gemini"
    return plan


def _openai_plan(prompt: str, *, timeout: float = 20.0) -> Optional[PromptPlan]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    body = json.dumps({
        "model": os.environ.get("SVGA_LLM_MODEL", "gpt-4o-mini"),
        "messages": [
            {"role": "system", "content": _LLM_SYSTEM},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }).encode()
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read())
        content = payload["choices"][0]["message"]["content"]
        data = json.loads(content)
    except (urllib.error.URLError, KeyError, ValueError, TimeoutError, OSError):
        return None
    plan = _plan_from_json(data)
    plan.source = "openai"
    return plan


def _plan_from_json(data: dict) -> PromptPlan:
    plan = PromptPlan(source="llm")
    plan.particles = [p for p in data.get("particles", []) if p in PARTICLE_WORDS]
    plan.motions = [m for m in data.get("motions", []) if m in MOTION_WORDS]
    for a in data.get("appearance", []) or []:
        kind = a.get("kind")
        if kind not in ("glow", "shadow", "neon", "tint"):
            continue
        col = a.get("color")
        color = tuple(int(c) for c in col[:3]) if isinstance(col, (list, tuple)) and len(col) >= 3 else None
        plan.appearance.append(AppearanceAction(kind=kind, color=color))
    try:
        plan.intensity = float(data.get("intensity", 1.0))
    except (TypeError, ValueError):
        plan.intensity = 1.0
    plan.intensity = max(0.2, min(3.0, plan.intensity))
    loop = data.get("loop")
    plan.loop = bool(loop) if isinstance(loop, bool) else None
    return plan


def build_plan(prompt: str, *, use_llm: bool = True) -> PromptPlan:
    """Return an effect plan, preferring the LLM when a key is configured."""
    if use_llm:
        llm = _llm_plan(prompt)
        if llm is not None and (llm.particles or llm.motions or llm.appearance):
            return llm
    return interpret_prompt(prompt)


# ---------------------------------------------------------------- application
def _default_target(project: Project) -> Optional[Layer]:
    """Pick the topmost non-particle (still) layer for motion/appearance."""
    for layer in reversed(project.layers):
        if not layer.frame_images:
            return layer
    return project.layers[-1] if project.layers else None


def apply_plan(
    project: Project,
    plan: PromptPlan,
    target: Optional[Layer] = None,
) -> List[str]:
    """Apply ``plan`` to ``project`` in place. Returns human-readable log lines.

    Caller is responsible for taking an undo snapshot before this and committing
    afterwards.
    """
    log: List[str] = []
    target = target or _default_target(project)
    fc = project.frame_count

    for name in plan.motions:
        if target is None:
            log.append(f"skipped motion '{name}' (no layer to animate)")
            continue
        motion.apply_preset(target, name, fc, intensity=plan.intensity)
        log.append(f"animation: {name} → {target.name}")

    for act in plan.appearance:
        if target is None:
            log.append(f"skipped {act.kind} (no layer)")
            continue
        if act.kind == "glow":
            appearance.apply_glow(target, color=act.color or (255, 220, 120),
                                  intensity=1.2 * plan.intensity)
            log.append(f"effect: glow → {target.name}")
        elif act.kind == "shadow":
            appearance.apply_shadow(target)
            log.append(f"effect: shadow → {target.name}")
        elif act.kind == "neon":
            appearance.apply_neon(target, color=act.color or (60, 200, 255))
            log.append(f"effect: neon → {target.name}")
        elif act.kind == "tint" and act.color is not None:
            appearance.tint_color(target, act.color, strength=0.5 * plan.intensity)
            log.append(f"effect: tint → {target.name}")

    for name in plan.particles:
        layer = particles.generate_particle_layer(
            name, project.width, project.height, fc, project.fps
        )
        project.add_layer(layer)
        log.append(f"particles: {name}")

    if plan.loop is not None:
        project.loop = plan.loop
        log.append(f"loop = {plan.loop}")

    return log


def apply_prompt(
    project: Project,
    prompt: str,
    target: Optional[Layer] = None,
    *,
    use_llm: bool = True,
) -> Tuple[PromptPlan, List[str]]:
    """Interpret ``prompt`` and apply it. Returns ``(plan, log)``."""
    plan = build_plan(prompt, use_llm=use_llm)
    log = apply_plan(project, plan, target)
    return plan, log
