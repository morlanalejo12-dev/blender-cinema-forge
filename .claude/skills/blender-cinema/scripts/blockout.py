#!/usr/bin/env python3
"""Blockout compositions: the same scene framed three or four different ways, decided in grey.

python3 blockout.py --scene base.blend --comp B --out blockout/B.blend
python3 blockout.py --list

A  as built      the archetype's own camera: the baseline to beat
B  low wide      24 mm from just above the ground, subject on the left third: scale and push
C  tele space    100 mm, slightly high, subject small on the right third: negative space, calm
D  high three-q  35 mm from 35 degrees up, three-quarter side: reads shape and footprint
Distances come from the framing solver (framing.py) so the subject fills the stated fraction
of the frame at that lens. The camera never goes below the floor. Thirds use lens shift, so
the camera still aims at the subject (a baked move stays centred on it).
Outside Blender it relaunches itself; the source .blend is never changed.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, HERE)

try:
    import bpy
except ImportError:
    bpy = None

# id: (name, lens, fill, elevation_deg, azimuth_deg, shift_x); None = keep the built camera
COMPOSITIONS = {
    "A": ("as built", None, None, None, None, 0.0),
    "B": ("low wide", 24, 0.62, -3.0, -20.0, 1 / 6),
    "C": ("tele space", 100, 0.3, 12.0, 25.0, -1 / 6),
    "D": ("high three-quarter", 35, 0.5, 35.0, -40.0, 0.0),
}


def describe(cid: str) -> str:
    name, lens, fill, el, az, shift = COMPOSITIONS[cid]
    if lens is None:
        return f"{cid} {name}"
    third = "left third" if shift > 0 else "right third" if shift < 0 else "centre"
    return f"{cid} {name}: {lens} mm, fill {fill:.0%}, elevation {el:g}, {third}"


def inside_blender():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--comp", required=True, choices=list(COMPOSITIONS))
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    sys.path.insert(0, os.path.join(SKILL, "templates"))
    import build_scene
    import scene_kit

    name, lens, fill, el, az, shift = COMPOSITIONS[a.comp]
    sc = bpy.context.scene
    subs = [o for o in sc.objects if o.name.startswith("SUBJECT")]
    if lens is not None:
        if not subs:
            sys.exit("blockout: no object named SUBJECT*; name the subject first")
        old = [o for o in sc.objects if o.type == "CAMERA"]
        for o in old:
            bpy.data.objects.remove(o, do_unlink=True)
        cam = build_scene.frame_subject(scene_kit, lens, fill, el, az)
        lo, hi = build_scene.bounds(subs)
        floor = lo.z + 0.04 * max(hi.z - lo.z, 0.1)
        if cam.location.z < floor:  # never under the floor; re-aim at the subject
            cam.location.z = floor
            scene_kit.aim(cam, tuple((lo + hi) / 2))
        cam.data.shift_x = shift
    elif sc.camera is None:
        sys.exit("blockout A keeps the built camera, but the scene has none")
    sc["bcf_composition"] = describe(a.comp)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), copy=True)
    print(f"[blockout] {describe(a.comp)}")
    print(f"saved {a.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--scene")
    ap.add_argument("--comp", choices=list(COMPOSITIONS))
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.list:
        for c in COMPOSITIONS:
            print(describe(c))
        return
    if not (a.scene and a.comp and a.out):
        sys.exit("pass --list, or --scene, --comp and --out")
    import blenderbin

    cmd = [
        blenderbin.require(),
        "-b",
        os.path.abspath(a.scene),
        "--python-exit-code",
        "1",
        "-P",
        os.path.abspath(__file__),
        "--",
        "--comp",
        a.comp,
        "--out",
        os.path.abspath(a.out),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    for ln in (p.stdout + p.stderr).splitlines():
        if ln.startswith(("[blockout]", "saved", "blockout", "Error", "Traceback")) or p.returncode:
            print(ln)
    if p.returncode or not os.path.exists(a.out):
        sys.exit(f"blockout {a.comp} failed on {a.scene}")


if __name__ == "__main__":
    import clierr

    clierr.run(inside_blender if bpy is not None else main, __file__)
