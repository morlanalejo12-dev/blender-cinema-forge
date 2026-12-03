#!/usr/bin/env python3
"""Guide clips for reference-to-video and camera-conditioned models. INSIDE Blender.

blender -b moved.blend -P guide.py -- --out packs/S010 [--depth] [--mask] [--long-edge 1280]

guide.mp4    flat-shaded playblast of the camera animation (Workbench, material colours):
             the motion, timing and layout reference for a model that takes a video input
depth.mp4    (--depth) near = white, far = black, normalised to the subject's depth range;
             values are sRGB-encoded (guide.json: depth_range_m, depth_encoding)
mask.mp4     (--mask) the subject (SUBJECT*) white on black, every frame
camera.json  per frame: Blender camera-to-world, OpenCV world-to-camera, fx fy cx cy, lens
Frames are rendered to a temporary folder and encoded with ffmpeg (H.264, yuv420p).
Nothing is saved back to the .blend.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys

try:
    import bpy
except ImportError:  # pure helpers below stay importable for tests
    bpy = None

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timing  # noqa: E402

ASPECTS = {"16:9": 16 / 9, "9:16": 9 / 16, "1:1": 1.0, "4:5": 4 / 5, "2.39:1": 2.39, "21:9": 21 / 9}
BLENDER_TO_CV = ((1, 0, 0, 0), (0, -1, 0, 0), (0, 0, -1, 0), (0, 0, 0, 1))


# ---------------------------------------------------------------- pure math


def matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def rigid_inverse(m):
    """Inverse of a rotation + translation 4x4 (R^T, -R^T t)."""
    r = [[m[j][i] for j in range(3)] for i in range(3)]
    t = [-sum(r[i][k] * m[k][3] for k in range(3)) for i in range(3)]
    return [r[0] + [t[0]], r[1] + [t[1]], r[2] + [t[2]], [0.0, 0.0, 0.0, 1.0]]


def w2c_opencv(c2w_blender):
    """Blender camera looks down -Z with +Y up; OpenCV looks down +Z with +Y down."""
    return rigid_inverse(matmul(c2w_blender, [list(r) for r in BLENDER_TO_CV]))


def intrinsics(lens, sensor_w, sensor_h, fit, w, h):
    """Pixel focal lengths and principal point, square pixels, no lens shift."""
    if fit == "VERTICAL":
        f = lens / sensor_h * h
    elif fit == "HORIZONTAL" or w >= h:  # AUTO fits sensor_width to the larger side
        f = lens / sensor_w * (w if fit == "HORIZONTAL" else max(w, h))
    else:
        f = lens / sensor_w * h
    return {"fx": f, "fy": f, "cx": w / 2, "cy": h / 2}


def resolution(aspect, long_edge):
    r = ASPECTS[aspect]
    w, h = (long_edge, long_edge / r) if r >= 1 else (long_edge * r, long_edge)
    return int(round(w / 2) * 2), int(round(h / 2) * 2)


def duration_notes(frames, fps):
    note = timing.provider_note("reference", frames, fps)
    return [note] if note else []


def project(w2c, k, p):
    """(x, y, depth) in pixels, origin top left, of a world point; None behind the camera."""
    v = [sum(w2c[i][n] * q for n, q in enumerate((*p, 1.0))) for i in range(3)]
    if v[2] <= 1e-6:
        return None
    return k["fx"] * v[0] / v[2] + k["cx"], k["fy"] * v[1] / v[2] + k["cy"], v[2]


def track_point(w2c, k, corners, w, h, frame):
    """Subject box on screen: centre and size as fractions of the frame, or None."""
    lo = [min(c[i] for c in corners) for i in range(3)]
    hi = [max(c[i] for c in corners) for i in range(3)]
    centre = project(w2c, k, [(a + b) / 2 for a, b in zip(lo, hi, strict=True)])
    px = [project(w2c, k, c) for c in corners]
    if centre is None or None in px:
        return None
    x0, x1 = min(p[0] for p in px) / w, max(p[0] for p in px) / w
    y0, y1 = min(p[1] for p in px) / h, max(p[1] for p in px) / h
    x, y = centre[0] / w, centre[1] / h
    return {
        "frame": frame,
        "x": round(x, 5),
        "y": round(y, 5),
        "w": round(x1 - x0, 5),
        "h": round(y1 - y0, 5),
        "inside": 0 <= x <= 1 and 0 <= y <= 1,
        "cropped": x0 < 0 or y0 < 0 or x1 > 1 or y1 > 1,
    }


# ---------------------------------------------------------------- inside Blender


def parse():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--aspect", choices=list(ASPECTS), default="16:9")
    ap.add_argument("--long-edge", type=int, default=1280)
    ap.add_argument("--depth", action="store_true")
    ap.add_argument("--mask", action="store_true")
    ap.add_argument("--subject", default="SUBJECT")
    ap.add_argument("--keep-frames", action="store_true", help="keep the PNG frames")
    return ap.parse_args(argv)


def png(sc, rgba=False):
    s = sc.render.image_settings
    if hasattr(s, "media_type"):
        s.media_type = "IMAGE"
    s.file_format = "PNG"
    s.color_mode, s.color_depth = ("RGBA" if rgba else "RGB"), "8"


def render_frames(sc, folder):
    os.makedirs(folder, exist_ok=True)
    sc.render.filepath = os.path.join(folder, "f_")
    bpy.ops.render.render(animation=True)


def encode(folder, fps, out, alpha=False):
    vf = "alphaextract,format=yuv420p" if alpha else "format=yuv420p"
    first = min(int(f[2:6]) for f in os.listdir(folder) if f.startswith("f_"))
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-framerate",
        timing.fps_str(fps),
        "-start_number",
        str(first),
    ]
    cmd += ["-i", os.path.join(folder, "f_%04d.png"), "-vf", vf, "-c:v", "libx264", "-crf", "16"]
    part = out + ".part.mp4"
    subprocess.run(cmd + ["-movflags", "+faststart", part], check=True)
    os.replace(part, out)


def flat(sc):
    if os.environ.get("BCF_NO_GPU"):  # Workbench needs OpenGL; a GPU-less machine crashes in it
        sc.render.engine = "CYCLES"
        sc.cycles.samples, sc.cycles.use_denoising = 4, False
        sc.view_settings.view_transform = "Standard"
        return
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "MATERIAL"
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    for m in bpy.data.materials:  # Workbench reads the viewport colour, not the node tree
        bsdf = next(
            (n for n in (m.node_tree.nodes if m.node_tree else []) if n.type == "BSDF_PRINCIPLED"),
            None,
        )
        if bsdf is not None:
            m.diffuse_color = tuple(bsdf.inputs["Base Color"].default_value)


def emission_override(name, build):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    build(nt, em)
    bpy.context.view_layer.material_override = m


def cycles_flat(sc):
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 1
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = False
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("GUIDE_BLACK")
    w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[
        "Strength"
    ].default_value = 0
    sc.world = w


def subject_range(sc, cam, prefix):
    """Near/far view distances of the subject over the clip, widened for its surroundings."""
    from mathutils import Vector

    obs = [o for o in sc.objects if o.name.startswith(prefix) and o.type == "MESH"]
    if not obs:
        return 0.1, cam.data.clip_end
    zs = []
    for f in range(sc.frame_start, sc.frame_end + 1, max(1, (sc.frame_end - sc.frame_start) // 8)):
        sc.frame_set(f)
        inv = cam.matrix_world.inverted()
        zs += [-(inv @ (o.matrix_world @ Vector(c))).z for o in obs for c in o.bound_box]
    near, far = max(min(zs), 0.01), max(zs)
    return near * 0.75, far + max(far - near, 1.0)  # room for what stands behind the subject


def depth(sc, cam, a):
    near, far = subject_range(sc, cam, a.subject)

    def build(nt, em):
        cd = nt.nodes.new("ShaderNodeCameraData")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.inputs[1].default_value, mr.inputs[2].default_value = near, far
        mr.inputs[3].default_value, mr.inputs[4].default_value = 1.0, 0.0  # near white
        nt.links.new(cd.outputs[1], mr.inputs[0])  # View Z Depth
        nt.links.new(mr.outputs[0], em.inputs[0])

    cycles_flat(sc)
    emission_override("GUIDE_DEPTH", build)
    png(sc)
    return near, far


def mask(sc, a):
    subject = [o for o in sc.objects if o.name.startswith(a.subject)]
    if not subject:
        sys.exit(f"--mask: no object named {a.subject}*; name the subject or pass --subject PREFIX")
    for o in sc.objects:
        if o.type in {"MESH", "CURVE", "SURFACE", "META", "FONT"} and o not in subject:
            o.is_holdout = True
    cycles_flat(sc)
    emission_override("GUIDE_MASK", lambda nt, em: None)
    sc.render.film_transparent = True
    png(sc, rgba=True)


def subject_track(sc, cam, prefix, w, h, frames):
    """Where the subject is on screen; frame numbers are zero-based from frame_start."""
    from mathutils import Vector

    out = []
    for f in frames:
        sc.frame_set(f)
        obs = [o for o in sc.objects if o.name.startswith(prefix) and o.type == "MESH"]
        if not obs:
            return []
        corners = [tuple(o.matrix_world @ Vector(c)) for o in obs for c in o.bound_box]
        d = cam.data
        k = intrinsics(d.lens, d.sensor_width, d.sensor_height, d.sensor_fit, w, h)
        w2c = w2c_opencv([list(r) for r in cam.matrix_world])
        p = track_point(w2c, k, corners, w, h, f - sc.frame_start)
        if p:
            out.append(p)
    return out


def camera_track(sc, cam, w, h):
    track = []
    for f in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f)
        c2w = [list(r) for r in cam.matrix_world]
        d = cam.data
        k = intrinsics(d.lens, d.sensor_width, d.sensor_height, d.sensor_fit, w, h)
        track.append(
            {
                "frame": f,
                "lens_mm": round(d.lens, 4),
                "c2w_blender": [[round(x, 6) for x in r] for r in c2w],
                "w2c_opencv": [[round(x, 6) for x in r] for r in w2c_opencv(c2w)],
                **{key: round(v, 3) for key, v in k.items()},
            }
        )
    return track


def main():
    a = parse()
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH: guide.py encodes the clips with it")
    a.out = os.path.abspath(a.out)
    os.makedirs(a.out, exist_ok=True)
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        sys.exit("the scene has no active camera")
    w, h = resolution(a.aspect, a.long_edge)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.use_compositing = sc.render.use_sequencer = False
    fps = timing.from_blender(sc.render.fps, sc.render.fps_base)
    n = sc.frame_end - sc.frame_start + 1
    files = {}

    flat(sc)
    png(sc)
    tmp = os.path.join(a.out, "_frames")
    shutil.rmtree(tmp, ignore_errors=True)  # frames of an earlier, longer run would mix in
    render_frames(sc, os.path.join(tmp, "guide"))
    encode(os.path.join(tmp, "guide"), fps, os.path.join(a.out, "guide.mp4"))
    files["guide"] = "guide.mp4"
    print(f"guide {n} frames -> {os.path.join(a.out, 'guide.mp4')}")

    depth_meta = {}
    if a.depth:
        near, far = depth(sc, cam, a)
        render_frames(sc, os.path.join(tmp, "depth"))
        encode(os.path.join(tmp, "depth"), fps, os.path.join(a.out, "depth.mp4"))
        depth_meta = {
            "depth_range_m": [round(near, 4), round(far, 4)],
            "depth_encoding": "near white, far black, linear in view depth, then sRGB transfer",
        }
        files["depth"] = "depth.mp4"
        print(f"depth {near:.2f}-{far:.2f} m -> {os.path.join(a.out, 'depth.mp4')}")
    if a.mask:
        mask(sc, a)
        render_frames(sc, os.path.join(tmp, "mask"))
        encode(os.path.join(tmp, "mask"), fps, os.path.join(a.out, "mask.mp4"), alpha=True)
        files["mask_clip"] = "mask.mp4"
        print(f"mask -> {os.path.join(a.out, 'mask.mp4')}")
    if not a.keep_frames:
        shutil.rmtree(tmp, ignore_errors=True)

    track = camera_track(sc, cam, w, h)
    with open(os.path.join(a.out, "camera.json"), "w", encoding="utf-8") as fh:
        json.dump(
            {
                "convention": "c2w_blender: camera looks -Z, +Y up. w2c_opencv: +Z forward, +Y down.",
                "resolution": [w, h],
                "fps": float(fps),
                "fps_ratio": timing.fps_str(fps),
                "frames": track,
            },
            fh,
            indent=1,
        )
    files["camera"] = "camera.json"
    meta = {
        "frames": [sc.frame_start, sc.frame_end],
        "fps": float(fps),
        "fps_ratio": timing.fps_str(fps),
        "frame_count": n,
        "seconds": round(timing.seconds(n, fps), 3),
        "resolution": [w, h],
        "files": files,
        **depth_meta,
        "move": json.loads(sc["bcf_move"]) if "bcf_move" in sc else None,
        "blender": bpy.app.version_string,
    }
    with open(os.path.join(a.out, "guide.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    for note in duration_notes(n, fps):
        print(f"[guide] {note}")
    print(
        f"wrote camera.json ({len(track)} frames) and guide.json; fov {math.degrees(cam.data.angle):.1f} deg"
    )


if __name__ == "__main__" and bpy is not None:
    import clierr

    clierr.run(main, __file__)
