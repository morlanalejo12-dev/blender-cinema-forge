#!/usr/bin/env python3
"""Keyframe plates for image-to-video. INSIDE Blender.

blender -b scene.blend -P still.py -- --out packs/S010 --shot S010 --target clay --aspect 16:9

--target plate    neutral: AgX with no look, exposure 0, no compositor (no grain/vignette/bloom)
--target clay     plate + mid-grey material override on the view layer, white lights
--target control  multilayer EXR with Z, normal, mist and object index, for conditioning
--pair            start_####.png at frame_start and end_####.png at frame_end
Nothing is saved back to the .blend: overrides live only in this background process.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import bpy

ASPECTS = {"16:9": 16 / 9, "9:16": 9 / 16, "1:1": 1.0, "4:5": 4 / 5, "2.39:1": 2.39, "21:9": 21 / 9}
CLAY_GREY = 0.18  # linear mid-grey reflectance


def parse():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--shot", required=True)
    ap.add_argument("--target", choices=["plate", "clay", "control"], default="plate")
    ap.add_argument("--aspect", choices=list(ASPECTS), default="16:9")
    ap.add_argument("--long-edge", type=int, default=2048)
    ap.add_argument("--frame", type=int, help="single plate frame; default frame_start")
    ap.add_argument("--pair", action="store_true", help="start at frame_start, end at frame_end")
    ap.add_argument("--samples", type=int)
    return ap.parse_args(argv)


def resolution(aspect, long_edge):
    r = ASPECTS[aspect]
    w, h = (long_edge, long_edge / r) if r >= 1 else (long_edge * r, long_edge)
    return int(round(w / 2) * 2), int(round(h / 2) * 2)


def set_format(s, file_format, multilayer=False):
    if hasattr(s, "media_type"):  # Blender 5.x picks the family first
        s.media_type = "MULTI_LAYER_IMAGE" if multilayer else "IMAGE"
    s.file_format = file_format


def neutral(sc):
    vs = sc.view_settings
    vs.view_transform, vs.exposure, vs.gamma = "AgX", 0.0, 1.0
    try:
        vs.look = "None"
    except TypeError:
        vs.look = "NONE"
    sc.render.use_compositing = False  # no baked grain, vignette or glare
    sc.render.use_sequencer = False
    sc.render.use_motion_blur = False  # a still plate: the video model adds motion
    sc.render.film_transparent = False


def clay(sc):
    m = bpy.data.materials.new("PLATE_CLAY")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (CLAY_GREY, CLAY_GREY, CLAY_GREY, 1.0)
    b.inputs["Roughness"].default_value = 0.6
    bpy.context.view_layer.material_override = m
    for ob in sc.objects:
        if ob.type == "LIGHT":
            if hasattr(ob.data, "use_temperature"):
                ob.data.use_temperature = False
            ob.data.color = (1.0, 1.0, 1.0)


def control(sc):
    vl = bpy.context.view_layer
    for p in ("use_pass_z", "use_pass_normal", "use_pass_mist", "use_pass_object_index"):
        if hasattr(vl, p):
            setattr(vl, p, True)
        else:
            print(f"[skip] {p}: not in this Blender")
    set_format(sc.render.image_settings, "OPEN_EXR_MULTILAYER", multilayer=True)
    sc.render.image_settings.color_depth = "32"


def main():
    a = parse()
    sc = bpy.context.scene
    os.makedirs(a.out, exist_ok=True)
    w, h = resolution(a.aspect, a.long_edge)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    if a.samples and hasattr(sc, "cycles"):
        sc.cycles.samples = a.samples

    neutral(sc)
    if a.target == "clay":
        clay(sc)
    if a.target == "control":
        control(sc)
        ext = "exr"
    else:
        set_format(sc.render.image_settings, "PNG")
        sc.render.image_settings.color_depth = "16"
        sc.render.image_settings.color_mode = "RGB"
        ext = "png"

    frames = {"start": a.frame if a.frame is not None else sc.frame_start}
    if a.pair:
        frames = {"start": sc.frame_start, "end": sc.frame_end}
    files = {}
    for role, f in frames.items():
        sc.frame_set(f)
        path = os.path.join(a.out, f"{role}_{f:04d}.{ext}")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        files[role] = os.path.basename(path)
        print(f"plate {role} frame {f} -> {path}")

    cam = sc.camera
    meta = {
        "shot": a.shot,
        "target": a.target,
        "aspect": a.aspect,
        "resolution": [w, h],
        "frames": frames,
        "files": files,
        "camera": cam.name if cam else None,
        "lens_mm": round(cam.data.lens, 3) if cam else None,
        "sensor_width_mm": cam.data.sensor_width if cam else None,
        "blend": bpy.data.filepath,
        "blender": bpy.app.version_string,
    }
    with open(os.path.join(a.out, "still.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    print("wrote still.json")


main()
