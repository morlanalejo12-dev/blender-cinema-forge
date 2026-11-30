"""Blockout preview for a video model: render a frame range in Eevee and deliver the reference set.

blender -b scene.blend -P previz.py -- --out previz/previz.mp4 [--plan plan.json] \
    [--start 1 --end 360] [--percent 100] [--samples 8] [--neutral-env]

Writes <out>.mp4, <out>_first.png (the start-image reference) and <out>_contact.jpg (one frame
every half second, to review before spending credits). Keep the .blend next to them.

--plan (from cast.py) paints each cast member its flat ID colour: use it when several characters
or props could be mistaken for each other. Without it the scene renders with its own simple
colours and a grey proxy for the character, which is enough for one hero. --neutral-env turns
every other surface light grey (emitters keep their light) when its colours compete with the IDs.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys

import bpy


def parse():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", help="cast plan from cast.py: paint the cast in ID colours")
    ap.add_argument("--out", required=True, help=".mp4 (PNG frames go next to it)")
    ap.add_argument("--start", type=int)
    ap.add_argument("--end", type=int)
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--neutral-env", action="store_true")
    return ap.parse_args(argv)


def id_material(name, rgb):
    m = bpy.data.materials.new(f"ID_{name}")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.55
    for key in ("Coat Weight", "Specular IOR Level"):
        if key in b.inputs:
            b.inputs[key].default_value = 0.0 if key == "Coat Weight" else 0.3
    m.diffuse_color = (*rgb, 1)
    return m


def tree(ob):
    yield ob
    for c in ob.children:
        yield from tree(c)


def paint(ob, material):
    if ob.type not in {"MESH", "CURVE", "SURFACE", "META", "FONT"}:
        return False
    if not ob.material_slots:
        ob.data.materials.append(material)
    for slot in ob.material_slots:
        slot.link = "OBJECT"
        slot.material = material
    return True


def emits(mat):
    if not mat or not mat.use_nodes:
        return False
    for n in mat.node_tree.nodes:
        if n.type == "EMISSION":
            return True
        s = n.inputs.get("Emission Strength") if n.type == "BSDF_PRINCIPLED" else None
        if s is not None and s.default_value > 0:
            return True
    return False


def main():
    a = parse()
    p = json.load(open(a.plan, encoding="utf-8")) if a.plan else {"cast": []}
    sc = bpy.context.scene
    painted = set()
    for m in p["cast"]:
        mat = id_material(m["id"], m["linear"])
        roots = [o for o in sc.objects if o.name.startswith(m["prefix"])]
        n = sum(paint(o, mat) for r in roots for o in tree(r) if o.name not in painted)
        painted.update(o.name for r in roots for o in tree(r))
        print(f"[previz] {m['color']:8} {m['prefix']}*: {n} object(s)")
        if not n:
            print(f"[previz] WARNING: nothing named {m['prefix']}* in this scene")
    if a.neutral_env:
        clay = id_material("environment", (0.55, 0.55, 0.55))
        for o in sc.objects:
            if o.name in painted or o.type != "MESH":
                continue
            if any(emits(s.material) for s in o.material_slots):
                continue
            paint(o, clay)

    if os.environ.get("BCF_NO_GPU"):  # Eevee needs OpenGL; a GPU-less machine crashes in it
        sc.render.engine = "CYCLES"
        sc.cycles.samples, sc.cycles.use_denoising = a.samples, False
    else:
        for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            try:
                sc.render.engine = e
                break
            except TypeError:
                continue
        ev = sc.eevee
        ev.taa_render_samples = a.samples
        for k in ("use_raytracing", "use_motion_blur"):
            if hasattr(ev, k):
                setattr(ev, k, False)
    sc.render.resolution_percentage = a.percent
    if a.start is not None:
        sc.frame_start = a.start
    if a.end is not None:
        sc.frame_end = a.end
    out = os.path.abspath(a.out)
    frames = os.path.splitext(out)[0] + "_frames"
    shutil.rmtree(frames, ignore_errors=True)
    os.makedirs(frames)
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = os.path.join(frames, "f_")
    bpy.ops.render.render(animation=True)
    fps = sc.render.fps / sc.render.fps_base
    w = sc.render.resolution_x * a.percent // 100 // 2 * 2
    h = sc.render.resolution_y * a.percent // 100 // 2 * 2
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-framerate", f"{fps:g}", "-start_number",
         str(sc.frame_start), "-i", os.path.join(frames, "f_%04d.png"),
         "-vf", f"scale={w}:{h},format=yuv420p", "-c:v", "libx264", "-crf", "18", out],
        check=True,
    )  # fmt: skip
    base = os.path.splitext(out)[0]
    first = os.path.join(frames, f"f_{sc.frame_start:04d}.png")
    shutil.copyfile(first, base + "_first.png")
    img = bpy.data.images.load(first)
    px = img.pixels[:]
    luma = sum(
        px[i] * 0.2126 + px[i + 1] * 0.7152 + px[i + 2] * 0.0722 for i in range(0, len(px), 4 * 97)
    )
    luma /= len(range(0, len(px), 4 * 97))
    shutil.rmtree(frames, ignore_errors=True)
    if luma < 0.02:  # a world volume, no light or a camera inside geometry renders black
        sys.exit(
            f"previz: the first frame is black (mean {luma:.3f}); check lights, volumes, camera"
        )
    n = sc.frame_end - sc.frame_start + 1
    if n < fps:
        print(f"previz {sc.frame_start}-{sc.frame_end} -> {out} (+ _first.png)")
        return
    rows = max(1, math.ceil(n / fps * 2 / 6))
    # drawtext needs an explicit font on Windows (without one, ffmpeg crashes looking for fontconfig)
    font = {
        "win32": "C\\:/Windows/Fonts/arial.ttf",
        "darwin": "/System/Library/Fonts/Supplemental/Arial.ttf",
    }.get(sys.platform, "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    stamp = (
        f"drawtext=fontfile='{font}':text='%{{pts\\:hms}}':x=6:y=6:fontsize=16:"
        "fontcolor=white:box=1:boxcolor=black@0.5"
    )
    if not os.path.exists(font.replace("\\:", ":")):
        stamp = "null"  # no font found: contact sheet without timestamps
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            out,
            "-vf",
            f"fps=2,scale=320:-2,{stamp},tile=6x{rows}",
            "-frames:v",
            "1",
            base + "_contact.jpg",
        ],
        check=False,
    )  # fmt: skip  one frame every half second, timestamped; a failure only loses the sheet
    print(f"previz {sc.frame_start}-{sc.frame_end} -> {out} (+ _first.png, _contact.jpg)")


main()
