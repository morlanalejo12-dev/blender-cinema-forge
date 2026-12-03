#!/usr/bin/env python3
"""Keyframe plates for image-to-video. INSIDE Blender.

blender -b scene.blend -P still.py -- --out packs/S010 --shot S010 --target clay --aspect 16:9

--target plate    neutral: AgX with no look, exposure 0, no compositor (no grain/vignette/bloom)
--target clay     plate + mid-grey material override on the view layer, white lights
--target control  multilayer EXR with Z, normal, mist and object index, for conditioning
--pair            start_####.png at frame_start and end_####.png at frame_end
--mask            mask_####.png: subject (objects named SUBJECT*) white on black, for the video model
Nothing is saved back to the .blend: overrides live only in this background process.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guide  # noqa: E402
import timing  # noqa: E402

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
    ap.add_argument(
        "--engine",
        choices=["cycles", "eevee"],
        help="render engine; default the scene's. eevee: seconds per plate, no GPU needed",
    )
    ap.add_argument(
        "--denoise",
        choices=["on", "off"],
        default="on",
        help="off: Cycles without OpenImageDenoise, noisier (recorded in still.json)",
    )
    ap.add_argument(
        "--track",
        choices=["none", "first", "all"],
        default="none",
        help="record where the subject is on screen: first frame, or every frame of a baked move",
    )
    ap.add_argument("--mask", action="store_true", help="also write mask_####.png of the subject")
    ap.add_argument("--subject", default="SUBJECT", help="name prefix of the subject objects")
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


def set_engine(sc, engine, denoise=True):
    """Cycles: adaptive sampling + denoiser, the cheap speed-ups. Eevee: whichever id this Blender has."""
    if engine == "eevee":
        for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            try:
                sc.render.engine = e
                break
            except TypeError:
                continue
    elif engine == "cycles":
        sc.render.engine = "CYCLES"
    if sc.render.engine == "CYCLES":
        c = sc.cycles
        c.use_adaptive_sampling, c.adaptive_threshold = True, max(c.adaptive_threshold, 0.02)
        c.use_denoising = denoise
        if not denoise:
            print("[still] WARN denoiser off: the plate is noisier")
        c.max_bounces, c.glossy_bounces = min(c.max_bounces, 8), min(c.glossy_bounces, 4)
        c.transparent_max_bounces = min(c.transparent_max_bounces, 8)
    print(f"[still] engine {sc.render.engine}")


def render_mask(sc, a, frame):
    """White subject on black: every non-subject object becomes a holdout, alpha becomes the mask."""
    import numpy as np

    subject = [o for o in sc.objects if o.name.startswith(a.subject)]
    if not subject:
        sys.exit(f"--mask: no object named {a.subject}*; name the subject or pass --subject PREFIX")
    for o in sc.objects:
        if o.type in {"MESH", "CURVE", "SURFACE", "META", "FONT"} and o not in subject:
            o.is_holdout = True
    bpy.context.view_layer.material_override = None
    sc.render.film_transparent = True
    if sc.render.engine == "CYCLES":  # only alpha matters: few samples, no bounces, no denoise
        sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = 16, False, 0
    s = sc.render.image_settings
    set_format(s, "PNG")
    s.color_mode, s.color_depth = "RGBA", "8"
    path = os.path.join(a.out, f"mask_{frame:04d}.png")
    sc.frame_set(frame)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(px)
    alpha = px[3::4].copy()
    px[0::4] = px[1::4] = px[2::4] = alpha
    px[3::4] = 1.0
    img.pixels.foreach_set(px)
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    print(
        f"mask frame {frame} -> {path} ({len(subject)} subject object(s), {alpha.mean():.1%} coverage)"
    )
    return os.path.basename(path)


def main():
    a = parse()
    # Blender resolves a relative render path against the drive root, not the CWD
    a.out = os.path.abspath(a.out)
    sc = bpy.context.scene
    os.makedirs(a.out, exist_ok=True)
    w, h = resolution(a.aspect, a.long_edge)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    set_engine(sc, a.engine, a.denoise == "on")
    cycles = sc.render.engine == "CYCLES"
    if a.samples and sc.render.engine == "CYCLES":
        sc.cycles.samples = a.samples
    elif a.samples and hasattr(sc, "eevee"):
        sc.eevee.taa_render_samples = a.samples

    sc.render.use_stamp_filename = False  # no local path in the PNG metadata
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

    samples = sc.cycles.samples if cycles else sc.eevee.taa_render_samples
    used_engine = sc.render.engine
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

    track = []
    if a.track != "none" and sc.camera:
        span = [frames["start"]] if a.track == "first" else range(sc.frame_start, sc.frame_end + 1)
        track = guide.subject_track(sc, sc.camera, a.subject, w, h, span)
        sc.frame_set(frames["start"])

    if a.mask:
        files["mask"] = render_mask(sc, a, frames["start"])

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
        "frame_range": [sc.frame_start, sc.frame_end],
        "fps": timing.fps_str(timing.from_blender(sc.render.fps, sc.render.fps_base)),
        "engine": used_engine,
        "samples": samples,
        "denoise": a.denoise == "on" if cycles else None,
        "subject_track": track,
        "move": json.loads(sc["bcf_move"]) if "bcf_move" in sc else None,  # from move.py
        "blend": os.path.basename(bpy.data.filepath),
        "blender": bpy.app.version_string,
    }
    with open(os.path.join(a.out, "still.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    print("wrote still.json")


import clierr  # noqa: E402

clierr.run(main, __file__)
