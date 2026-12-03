#!/usr/bin/env python3
"""Proxy -> real asset: replace the SUBJECT* proxy with a model, keep everything else.

python3 asset_swap.py --scene looks/sodium_night.blend --model car.glb --out build/scene.blend \
    [--credit "Car by X, CC BY 4.0, https://..."] [--generated]

The model takes the proxy's footprint and floor contact (same largest dimension, centred on
it, resting on its base). The composition survives: the camera keeps its lens, direction and
shift and moves along its line of sight so the model fills the frame as the proxy did
(--keep-camera leaves it exactly where it was). Lights and look are untouched. Every swap adds a line to CREDITS.md next to
--out (no asset enters a scene without one). --generated marks an image-to-3D or text-to-3D
mesh: it is fine as a proxy or far away, weak as a hero; director.py warns when it fills
more than 15% of the frame. Outside Blender it relaunches itself.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

try:
    import bpy
except ImportError:
    bpy = None

GENERATED_HERO_MAX = 0.15  # mask coverage above which a generated mesh is called a hero


def credit_line(model: str, credit: str | None, generated: bool) -> str:
    who = credit or "UNKNOWN SOURCE: add author, licence and URL before publishing"
    tag = " (generated mesh)" if generated else ""
    return f"- {os.path.basename(model)}{tag}: {who} ({dt.date.today().isoformat()})"


def write_credit(out_blend: str, line: str) -> str:
    path = os.path.join(os.path.dirname(os.path.abspath(out_blend)), "CREDITS.md")
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    if not lines:
        lines = ["# Credits", ""]
    key = "- " + line[2:].split(":")[0].split(" (")[0]  # "- model.glb", tag or not
    lines = [ln for ln in lines if not ln.startswith((key + ":", key + " ("))] + [line]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return path


def frame_size(bounds, res_x=16, res_y=9):
    """(centre, size in frame units): what the framing solver fits, height or width,
    whichever fills the frame first at this aspect (framing.py)."""
    lo, hi = bounds
    long = max(res_x, res_y)
    h, w = hi.z - lo.z, max(hi.x - lo.x, hi.y - lo.y)
    return (lo + hi) / 2, max(h / (res_y / long), w / (res_x / long))


def inside_blender():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--generated", action="store_true")
    ap.add_argument("--keep-camera", action="store_true")
    a = ap.parse_args(argv)
    import build_scene

    proxies = [o for o in bpy.data.objects if o.name.startswith("SUBJECT")]
    if not proxies:
        sys.exit("asset_swap: no SUBJECT* proxy in the scene to replace")
    r = bpy.context.scene.render
    old_c, old_s = frame_size(build_scene.bounds(proxies), r.resolution_x, r.resolution_y)
    sub = build_scene.import_subject(a.model)
    sc = bpy.context.scene
    cam = sc.camera
    if cam and not a.keep_camera and not (cam.animation_data and cam.animation_data.action):
        subs = [o for o in sc.objects if o.name.startswith("SUBJECT")] or [sub]
        new_c, new_s = frame_size(build_scene.bounds(subs), r.resolution_x, r.resolution_y)
        k = new_s / max(old_s, 1e-6)
        cam.location = new_c + (cam.location - old_c) * k
        if cam.data.dof.use_dof:
            cam.data.dof.focus_distance *= k
        print(f"[swap] camera moved along its axis x{k:.2f} to keep the framing")
    sc["bcf_subject_file"] = os.path.basename(a.model)
    sc["bcf_subject_generated"] = bool(a.generated)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), copy=True)
    print(f"[swap] {os.path.basename(a.model)} -> {sub.name}, camera and look kept")
    print(f"saved {a.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scene", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--credit", help="author, licence and URL of the model")
    ap.add_argument("--generated", action="store_true", help="the mesh was made by a 3D generator")
    ap.add_argument("--keep-camera", action="store_true", help="do not reframe for the new size")
    a = ap.parse_args()
    for f in (a.scene, a.model):
        if not os.path.exists(f):
            raise FileNotFoundError(f)
    import blenderbin

    cmd = (
        [
            blenderbin.require(),
            "-b",
            os.path.abspath(a.scene),
            "--python-exit-code",
            "1",
            "-P",
            os.path.abspath(__file__),
            "--",
            "--model",
            os.path.abspath(a.model),
            "--out",
            os.path.abspath(a.out),
        ]
        + (["--generated"] if a.generated else [])
        + (["--keep-camera"] if a.keep_camera else [])
    )
    p = subprocess.run(cmd, capture_output=True, text=True)
    for ln in (p.stdout + p.stderr).splitlines():
        if (
            ln.startswith(("[swap]", "[subject]", "saved", "asset_swap", "--subject", "Error"))
            or p.returncode
        ):
            print(ln)
    if p.returncode or not os.path.exists(a.out):
        sys.exit(f"asset swap failed for {a.model}")
    path = write_credit(a.out, credit_line(a.model, a.credit, a.generated))
    if not a.credit:
        print(f"WARN no --credit: fill in {path} before publishing")
    print(f"credits: {path}")


if __name__ == "__main__":
    import clierr

    clierr.run(inside_blender if bpy is not None else main, __file__)
