#!/usr/bin/env python3
"""Resumable per-frame renderer. INSIDE Blender.

blender -b scene.blend -P render_sequence.py -- --out renders/S010 --shot S010 [--proxy]

--format png   (default) 16-bit, AgX baked. Delivery ready.
--format dpx            10-bit, AgX baked. Master format, no downstream tonemap.
--format exr-multilayer  passes for compositing. Linear, needs an explicit transform.
--percent / --samples    override resolution and samples for test renders.
"""

from __future__ import annotations

import argparse
import os
import sys
import time

import bpy


def parse():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--shot", required=True)
    ap.add_argument("--start", type=int)
    ap.add_argument("--end", type=int)
    ap.add_argument("--proxy", action="store_true")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--format", choices=["png", "dpx", "exr", "exr-multilayer"], default="png")
    ap.add_argument("--percent", type=int, help="override resolution_percentage")
    ap.add_argument("--samples", type=int, help="override render samples")
    return ap.parse_args(argv)


def set_format(s, file_format, multilayer=False):
    """Blender 5.x selects the format family with media_type first; 4.x has no media_type."""
    if hasattr(s, "media_type"):
        s.media_type = "MULTI_LAYER_IMAGE" if multilayer else "IMAGE"
    s.file_format = file_format


def bake_view(sc, s):
    """Blender writes DPX as a linear format: without an override it gets no view transform."""
    if not getattr(s, "has_linear_colorspace", False):
        return
    vt = sc.view_settings.view_transform
    s.color_management = "OVERRIDE"
    for name in (f"{vt} Base sRGB", f"{vt} sRGB", "sRGB"):
        try:
            s.linear_colorspace_settings.name = name
            print(f"dpx: baked {name}")
            break
        except TypeError:
            continue
    if sc.view_settings.look not in ("None", "NONE", ""):
        print(f"[warn] look '{sc.view_settings.look}' is not baked into DPX; grade it downstream")


def configure(sc, fmt):
    s = sc.render.image_settings
    if fmt == "exr-multilayer":
        set_format(s, "OPEN_EXR_MULTILAYER", multilayer=True)
        s.color_depth = "16"
        return "exr"
    if fmt == "exr":
        set_format(s, "OPEN_EXR")
        s.color_depth = "32"
        s.color_mode = "RGB"
        return "exr"
    if fmt == "dpx":
        set_format(s, "DPX")
        s.color_depth = "10"
        s.color_mode = "RGB"
        bake_view(sc, s)
        return "dpx"
    set_format(s, "PNG")
    s.color_depth = "16"
    s.color_mode = "RGB"
    s.compression = 15
    return "png"


def main():
    a = parse()
    # Blender resolves a relative render path against the drive root, not the CWD
    a.out = os.path.abspath(a.out)
    sc = bpy.context.scene
    start = a.start if a.start is not None else sc.frame_start
    end = a.end if a.end is not None else sc.frame_end
    os.makedirs(a.out, exist_ok=True)

    ext = configure(sc, a.format)
    sc.render.use_overwrite = True
    sc.render.use_placeholder = True
    if a.proxy:
        sc.render.resolution_percentage = 33
        set_format(sc.render.image_settings, "PNG")
        sc.render.image_settings.color_depth = "8"
        ext = "png"
        if hasattr(sc, "cycles"):
            sc.cycles.samples = min(sc.cycles.samples, 16)
            sc.cycles.use_denoising = False
        sc.render.use_motion_blur = False
    if a.percent:
        sc.render.resolution_percentage = a.percent
    if a.samples:
        if hasattr(sc, "cycles"):
            sc.cycles.samples = a.samples
        if hasattr(sc, "eevee"):
            sc.eevee.taa_render_samples = a.samples

    todo = list(range(start, end + 1, a.step))
    t0, done = time.time(), 0
    for f in todo:
        path = os.path.join(a.out, f"{a.shot}_{f:04d}.{ext}")
        if os.path.exists(path) and os.path.getsize(path) > 1024 and not a.force:
            print(f"skip {f}")
            continue
        sc.frame_set(f)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        done += 1
        rate = (time.time() - t0) / done
        eta = rate * (len(todo) - done) / 60
        print(f"frame {f} ok  avg {rate:.1f}s  eta {eta:.1f}min", flush=True)

    print(f"finished {done}/{len(todo)} in {(time.time() - t0) / 60:.1f}min")


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clierr  # noqa: E402

clierr.run(main, __file__)
