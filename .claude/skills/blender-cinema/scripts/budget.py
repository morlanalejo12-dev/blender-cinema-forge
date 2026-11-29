#!/usr/bin/env python3
"""Scene budgets and layer contrast for simple scenes. Pure Python, no bpy.

A simple scene has three depth layers (bg, mid, subject), a hard cap on objects, materials
and lights per archetype, flat albedo (no texture nodes), no scatter or displacement, and at
least MIN_CONTRAST of perceived value between adjacent layers so a video model can read them.
"""

from __future__ import annotations

ARCHETYPES = {
    "product_void": {"objects": 4, "materials": 3, "lights": 3, "hdri": False},
    "portrait_stage": {"objects": 5, "materials": 4, "lights": 3, "hdri": False},
    "interior_corridor": {"objects": 12, "materials": 5, "lights": 4, "hdri": False},
    "landscape_layer": {"objects": 8, "materials": 4, "lights": 2, "hdri": True},
    "abstract_loop": {"objects": 6, "materials": 2, "lights": 2, "hdri": False},
}
MIN_CONTRAST = 0.25
LAYERS = ("bg", "mid", "subject")
FORBIDDEN_MODIFIERS = {"DISPLACE", "PARTICLE_SYSTEM", "OCEAN"}


def srgb(c: float) -> float:
    """Linear channel to sRGB-encoded, 0-1."""
    c = min(max(c, 0.0), 1.0)
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def value(rgb) -> float:
    """Perceived value of a linear albedo: Rec.709 luma of the sRGB-encoded color."""
    r, g, b = (srgb(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def check_budget(archetype, objects, materials, lights, textures=0, forbidden=()):
    """Errors for a simple scene; empty list means within budget."""
    if archetype not in ARCHETYPES:
        return [f"unknown archetype {archetype!r}; use one of {', '.join(ARCHETYPES)}"]
    cap = ARCHETYPES[archetype]
    errs = []
    for kind, n in (("objects", objects), ("materials", materials), ("lights", lights)):
        if n > cap[kind]:
            errs.append(f"{n} {kind} > {cap[kind]} allowed for {archetype}; remove or merge some")
    if textures:
        errs.append(f"{textures} texture node(s): simple mode is flat albedo, use --detail rich")
    for name in forbidden:
        errs.append(f"{name}: scatter/displacement is not allowed in simple mode")
    return errs


def check_layers(layers: dict) -> list[str]:
    """layers maps bg/mid/subject to a linear RGB; adjacent layers need MIN_CONTRAST of value."""
    missing = [k for k in LAYERS if k not in layers]
    if missing:
        return [f"missing layer(s) {', '.join(missing)}: tag bg, mid and subject"]
    errs = []
    for a, b in zip(LAYERS, LAYERS[1:], strict=False):
        d = abs(value(layers[a]) - value(layers[b]))
        if d < MIN_CONTRAST:
            errs.append(
                f"{a}/{b} value contrast {d:.2f} < {MIN_CONTRAST}: lighten or darken one layer"
            )
    return errs
