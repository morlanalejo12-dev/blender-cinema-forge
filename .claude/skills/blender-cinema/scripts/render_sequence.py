#!/usr/bin/env python3
"""Resumable per-frame renderer. INSIDE Blender.

blender -b scene.blend -P render_sequence.py -- --out renders/S010 --shot S010 [--proxy]
"""
from __future__ import annotations
import argparse, os, sys, time

import bpy


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--shot", required=True)
    ap.add_argument("--start", type=int)
    ap.add_argument("--end", type=int)
    ap.add_argument("--proxy", action="store_true")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--force", action="store_true")
    return ap.parse_args(argv)


def main():
    a = parse()
    sc = bpy.context.scene
    start = a.start if a.start is not None else sc.frame_start
    end = a.end if a.end is not None else sc.frame_end
    os.makedirs(a.out, exist_ok=True)

    sc.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    sc.render.image_settings.color_depth = "16"
    sc.render.use_overwrite = True
    sc.render.use_placeholder = True
    if a.proxy:
        sc.render.resolution_percentage = 33
        sc.render.image_settings.file_format = "PNG"
        if sc.render.engine == "CYCLES":
            sc.cycles.samples = min(sc.cycles.samples, 16)
            sc.cycles.use_denoising = False
        sc.render.use_motion_blur = False

    todo = list(range(start, end + 1, a.step))
    t0 = time.time()
    done = 0
    for f in todo:
        ext = "png" if a.proxy else "exr"
        path = os.path.join(a.out, f"{a.shot}_{f:04d}.{ext}")
        if os.path.exists(path) and os.path.getsize(path) > 1024 and not a.force:
            print(f"skip {f}")
            continue
        sc.frame_set(f)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        done += 1
        elapsed = time.time() - t0
        rate = elapsed / done
        eta = rate * (len(todo) - done)
        print(f"frame {f} ok  avg {rate:.1f}s  eta {eta/60:.1f}min", flush=True)

    print(f"finished {done}/{len(todo)} in {(time.time()-t0)/60:.1f}min")


main()
