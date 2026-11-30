#!/usr/bin/env python3
"""Bake a named camera move so the start and end plates match the move exactly.

python3 move.py --scene scene.blend --move dolly_in --seconds 5 --out moved.blend [--amount 0.25]

Moves (names from presets/higgsfield_map.json): static, dolly_in, dolly_out, truck_left,
truck_right, crane_up, crane_down, orbit, turntable, pan_left, pan_right, crash_zoom_in,
rack_focus (camera holds; focus pulls from the background to the subject).
Every frame is keyed (no handle surprises). Ease in and out by default; turntable is linear.
Pan and orbit obey the judder rule in framing.py: eased peak speed (1.5x the average)
<= HFOV/7 deg/s. With no --arc the arc is 90% of that limit; a larger --arc fails unless
--allow-fast. The move is written to the scene as the custom property bcf_move, which
still.py copies into still.json and pack_shot.py reads.
The math is pure Python (tested); outside Blender the script relaunches itself.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import framing  # noqa: E402

try:
    import bpy
    from mathutils import Vector
except ImportError:
    bpy = None

BAKEABLE = {
    "static",
    "dolly_in",
    "dolly_out",
    "truck_left",
    "truck_right",
    "crane_up",
    "crane_down",
    "orbit",
    "turntable",
    "pan_left",
    "pan_right",
    "crash_zoom_in",
    "rack_focus",
}
ANGULAR = {"orbit", "pan_left", "pan_right"}  # judder rule applies
DEFAULT_AMOUNT = {"dolly": 0.25, "truck": 0.2, "crane": 0.3, "zoom": 1.6, "rack": 3.0}
RACK_FSTOP = 2.0  # shallow enough that the pull reads on a plate
EASE_PEAK = 1.5  # peak / average speed of smoothstep


# ---------------------------------------------------------------- pure math


def ease(t: float, kind: str = "ease_in_out") -> float:
    t = min(max(t, 0.0), 1.0)
    return t if kind == "linear" else t * t * (3 - 2 * t)


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b, strict=True))


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b, strict=True))


def _mul(a, s):
    return tuple(x * s for x in a)


def _norm(a):
    n = math.sqrt(sum(x * x for x in a))
    return tuple(x / n for x in a)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _rot_z(v, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2])


def max_arc(seconds: float, sensor_w: float, lens: float, eased: bool = True) -> float:
    """Largest pan/orbit arc (deg) that stays under HFOV/7 deg/s at its peak."""
    return framing.max_pan_deg_s(sensor_w, lens) * seconds / (EASE_PEAK if eased else 1.0)


def pose(move, t, cam, target, lens, amount=None, arc=None):
    """Camera at normalised time t. Returns (location, aim point or None, lens).
    aim None keeps the start rotation (dolly, truck: the frame translates, it does not turn)."""
    lin = move == "turntable"
    e = ease(t, "linear" if lin else "ease_in_out")
    d = math.dist(cam, target)
    fwd = _norm(_sub(target, cam))
    if move in ("static", "rack_focus"):
        return cam, None, lens
    if move in ("dolly_in", "dolly_out"):
        k = (amount or DEFAULT_AMOUNT["dolly"]) * d * e * (1 if move == "dolly_in" else -1)
        return _add(cam, _mul(fwd, k)), None, lens
    if move in ("truck_left", "truck_right"):
        right = _norm(_cross(fwd, (0.0, 0.0, 1.0)))
        k = (amount or DEFAULT_AMOUNT["truck"]) * d * e * (1 if move == "truck_right" else -1)
        return _add(cam, _mul(right, k)), None, lens
    if move in ("crane_up", "crane_down"):
        k = (amount or DEFAULT_AMOUNT["crane"]) * d * e * (1 if move == "crane_up" else -1)
        return _add(cam, (0.0, 0.0, k)), target, lens
    if move in ("orbit", "turntable"):
        deg = 360.0 if move == "turntable" else arc
        return _add(target, _rot_z(_sub(cam, target), deg * e)), target, lens
    if move in ("pan_left", "pan_right"):
        deg = arc * e * (1 if move == "pan_left" else -1)
        return cam, _add(cam, _rot_z(_sub(target, cam), deg)), lens
    if move == "crash_zoom_in":
        return cam, None, lens * (1 + ((amount or DEFAULT_AMOUNT["zoom"]) - 1) * e)
    raise ValueError(f"{move} is not bakeable")


def focus(t, d, amount=None):
    """rack_focus distance at t: from amount x the subject distance (background) to the subject."""
    k = amount or DEFAULT_AMOUNT["rack"]
    return d * (k + (1 - k) * ease(t))


def plan(move, seconds, fps, sensor_w, lens, arc=None, allow_fast=False):
    """Validate a move. Returns (frames, arc, notes); raises SystemExit with a fix."""
    if move not in BAKEABLE:
        raise SystemExit(
            f"{move} cannot be baked (it needs a model-side preset or a rig); "
            f"bakeable: {', '.join(sorted(BAKEABLE))}"
        )
    if seconds <= 0:
        raise SystemExit("--seconds must be > 0")
    frames = max(2, round(seconds * fps))
    notes = []
    if move in ANGULAR:
        limit = max_arc(seconds, sensor_w, lens)
        if arc is None:
            arc = round(0.9 * limit, 2)
            notes.append(f"arc {arc} deg (90% of the {limit:.1f} deg judder limit)")
        elif abs(arc) > limit and not allow_fast:
            raise SystemExit(
                f"{move} {arc} deg in {seconds} s peaks at {EASE_PEAK * abs(arc) / seconds:.1f} deg/s, "
                f"over HFOV/7 = {framing.max_pan_deg_s(sensor_w, lens):.2f} deg/s at {lens} mm: "
                f"use --arc {limit:.1f} or less, more --seconds, or --allow-fast"
            )
    return frames, arc, notes


# ---------------------------------------------------------------- inside Blender


def subject_center(name):
    bpy.context.view_layer.update()
    obs = [o for o in bpy.data.objects if o.name.startswith(name) and o.type == "MESH"]
    if not obs:
        return None
    pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
    return tuple((min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3))


def inside_blender():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    a = parser().parse_args(argv)
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        sys.exit("the scene has no active camera: add one or run build_scene.py first")
    fps = sc.render.fps / sc.render.fps_base
    lens0 = cam.data.lens
    r = sc.render
    hsensor = framing.horizontal_sensor(cam.data.sensor_width, r.resolution_x, r.resolution_y)
    frames, arc, notes = plan(a.move, a.seconds, fps, hsensor, lens0, a.arc, a.allow_fast)
    bpy.context.view_layer.update()
    c0 = tuple(cam.matrix_world.translation)
    target = subject_center(a.subject)
    if target is None:  # no subject: aim at the focus distance along the view
        fwd = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        dist = cam.data.dof.focus_distance or 5.0
        target = tuple(Vector(c0) + fwd * dist)
        notes.append(f"no {a.subject}* object: target {dist:.2f} m along the view")
    rot0 = cam.matrix_world.to_quaternion()
    cam.parent = None
    cam.constraints.clear()
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    rack = a.move == "rack_focus"
    if rack:
        dof = cam.data.dof
        dof.use_dof, dof.focus_object = True, None
        dof.aperture_fstop = min(dof.aperture_fstop, RACK_FSTOP)
        d_subject = math.dist(c0, target)
    cam.rotation_mode = "QUATERNION"
    sc.frame_start, sc.frame_end = 1, frames
    for f in range(1, frames + 1):
        t = (f - 1) / (frames - 1)
        loc, aim, lens = pose(a.move, t, c0, target, lens0, a.amount, arc)
        cam.location = loc
        if aim is None:
            cam.rotation_quaternion = rot0
        else:
            cam.rotation_quaternion = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y")
        cam.data.lens = lens
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
        if rack:
            cam.data.dof.focus_distance = focus(t, d_subject, a.amount)
            cam.data.dof.keyframe_insert("focus_distance", frame=f)
    meta = {"move": a.move, "seconds": a.seconds, "fps": fps, "frames": [1, frames], "arc_deg": arc}
    sc["bcf_move"] = json.dumps(meta)
    for n in notes:
        print(f"[move] {n}")
    out = os.path.abspath(a.out)
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print(f"baked {a.move}: frames 1-{frames} at {fps:g} fps -> {out}")


# ---------------------------------------------------------------- launcher


def parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scene", help="required outside Blender")
    ap.add_argument("--move", required=True)
    ap.add_argument("--seconds", type=float, default=5.0)
    ap.add_argument("--out", required=True, help="new .blend; the source is never overwritten")
    ap.add_argument(
        "--amount",
        type=float,
        help="fraction of distance (dolly, truck, crane), zoom factor, or rack start x subject distance",
    )
    ap.add_argument("--arc", type=float, help="degrees for orbit and pan")
    ap.add_argument("--subject", default="SUBJECT", help="name prefix of the subject objects")
    ap.add_argument("--allow-fast", action="store_true", help="skip the HFOV/7 judder limit")
    return ap


def launch():
    a = parser().parse_args()
    if not a.scene:
        sys.exit("--scene is required: the .blend to move")
    if os.path.abspath(a.scene) == os.path.abspath(a.out):
        sys.exit("--out must differ from --scene: never overwrite the source")
    import blenderbin

    exe = blenderbin.require()
    argv = [x for x in sys.argv[1:]]
    i = argv.index("--scene")
    del argv[i : i + 2]
    cmd = [exe, "-b", a.scene, "--python-exit-code", "1", "-P", __file__, "--", *argv]
    p = subprocess.run(cmd, capture_output=True, text=True)
    for line in p.stdout.splitlines():
        if line.startswith(("[move]", "baked", "Error")):
            print(line)
    for line in p.stderr.splitlines():  # sys.exit messages and clierr hints
        if line.strip():
            print(line)
    if p.returncode or not os.path.exists(a.out):
        sys.exit(f"move failed for {a.move}; see the lines above")


if __name__ == "__main__":
    import clierr

    clierr.run(inside_blender if bpy is not None else launch, __file__)
