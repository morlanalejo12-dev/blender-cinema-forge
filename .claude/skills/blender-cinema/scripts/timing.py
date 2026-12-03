"""One calculation of frames, rates and durations for every script. Pure Python.

Rates are exact fractions: 24, "24", "24000/1001", or a decimal that names an NTSC rate
(23.976, 29.97, 59.94). Frame counts are integers; seconds are always frames / fps.

Three different limits, never mixed:
  SEQUENCE_MAX_S   a whole piece (shotlist project.duration_s)
  SHOT_MIN_S / SHOT_MAX_S   one shot or one generated clip (brief, forge)
  EDIT_SHOT_MAX_S  editorial rule of plan.py for a shot inside an edited piece
plus provider_limits(model): what presets/models.json documents for that model, if anything.
"""

from __future__ import annotations

import json
import math
import os
from fractions import Fraction

SEQUENCE_MAX_S = 600
SHOT_MIN_S, SHOT_MAX_S = 1, 30
EDIT_SHOT_MAX_S = 10
NTSC = {Fraction(n * 1000, 1001) for n in (24, 30, 48, 60, 120)}
MODELS_JSON = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "presets", "models.json"
)


def number(value, what):
    """A finite int/float, or SystemExit. Booleans are not numbers here."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise SystemExit(f"{what} must be a number, got {value!r}")
    return value


def whole(value, what):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise SystemExit(f"{what} must be a whole number >= 1, got {value!r}")
    return value


def parse_fps(value) -> Fraction:
    if isinstance(value, Fraction):
        rate = value
    else:
        try:
            if isinstance(value, bool):
                raise ValueError
            rate = Fraction(str(value).strip())
        except (ValueError, ZeroDivisionError):
            raise SystemExit(
                f"fps must be a number or a ratio like 24000/1001, got {value!r}"
            ) from None
    for exact in NTSC:
        if rate != exact and abs(rate - exact) < Fraction(1, 1000):
            return exact
    if not 1 <= rate <= 240:
        raise SystemExit(f"fps must be between 1 and 240, got {value!r}")
    return rate


def fps_str(rate: Fraction) -> str:
    """'24' or '24000/1001': what ffmpeg -framerate and our JSON files take."""
    return str(rate)


def frames(seconds, fps) -> int:
    return max(1, round(Fraction(str(number(seconds, "seconds"))) * parse_fps(fps)))


def seconds(n_frames, fps) -> float:
    return float(n_frames / parse_fps(fps))


def blender_rate(fps) -> tuple[int, float]:
    """(render.fps, render.fps_base) whose ratio is this rate."""
    rate = parse_fps(fps)
    whole_fps = math.ceil(rate)
    return whole_fps, float(whole_fps / rate)


def from_blender(fps: int, fps_base: float) -> Fraction:
    """Exact rate back from Blender, whose fps_base is a 32-bit float."""
    return parse_fps(Fraction(fps / fps_base).limit_denominator(1001))


def check_shot(n_frames, fps, what="shot"):
    s = seconds(n_frames, fps)
    if not SHOT_MIN_S <= s <= SHOT_MAX_S:
        raise SystemExit(
            f"{what}: {n_frames} frames at {fps_str(parse_fps(fps))} fps is {s:.3g} s; "
            f"one shot lasts {SHOT_MIN_S} to {SHOT_MAX_S} s, split it or change the frames"
        )
    return s


def provider_limits(model):
    """(min, max) seconds documented for the model, or None when nothing is documented."""
    entry = json.load(open(MODELS_JSON, encoding="utf-8")).get(model, {})
    if "min_seconds" not in entry:
        return None
    return entry["min_seconds"], entry["max_seconds"]


def provider_note(model, n_frames, fps):
    lim, s = provider_limits(model), seconds(n_frames, fps)
    if lim and not lim[0] <= s <= lim[1]:
        return f"{s:.2f} s is outside {lim[0]:g}-{lim[1]:g} s, the usual range of {model} inputs; check your model's limit"
    return None
