"""Camera path check, frame by frame, before the full render.

blender -b scene.blend -P camcheck.py -- [--subject PADDLER[,ROCKET]] [--clearance 0.4] \
    [--max-turn 3.0] [--max-roll 3.0] [--ignore SMOKE,CLOUD] [--json camcheck.json]

--subject takes comma-separated prefixes: the subject is in frame when any of them is (for a shot
whose subject changes). --ignore lists prefixes the camera may fly through (clouds, smoke, mist).

Reports, as frame ranges:
  collision   geometry closer than --clearance (m) to the camera in any of 26 directions
  turn        view direction turns more than --max-turn degrees in one frame (a whip pan)
  roll        horizon tilted more than --max-roll degrees
  hidden      no part of the --subject objects inside the frame
Exit 1 if any collision, turn or roll range exists; hidden is reported but allowed (brief
occlusions are fine, the subject must stay readable through the tracking sections).
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def parse():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--subject", help="object-name prefix(es) of the subject, comma-separated")
    ap.add_argument("--ignore", default="", help="prefixes the camera may pass through")
    ap.add_argument("--clearance", type=float, default=0.4)
    ap.add_argument("--max-turn", type=float, default=3.0)
    ap.add_argument("--max-roll", type=float, default=3.0)
    ap.add_argument(
        "--allow-turn",
        default="",
        help="frame ranges where fast turns are intended (a flick), e.g. 96-110,300-305",
    )
    ap.add_argument("--json")
    return ap.parse_args(argv)


def frame_set(spec):
    out = set()
    for part in filter(None, spec.split(",")):
        a, _, b = part.partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return out


def marker_camera(sc, f):
    """The camera a timeline marker binds at frame f (multi-camera cuts), else the scene camera."""
    bound = [m for m in sc.timeline_markers if m.camera and m.frame <= f]
    return max(bound, key=lambda m: m.frame).camera if bound else sc.camera


DIRS = [
    Vector(d).normalized()
    for d in itertools.product((-1, 0, 1), repeat=3)
    if any(d)
]  # fmt: skip


def ranges(frames):
    out = []
    for f in sorted(frames):
        if out and f == out[-1][1] + 1:
            out[-1][1] = f
        else:
            out.append([f, f])
    return [f"{a}-{b}" if a != b else f"{a}" for a, b in out]


def main():
    a = parse()
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        sys.exit("no active camera")
    prefixes = tuple(p for p in (a.subject or "").split(",") if p)
    ignore = tuple(p for p in a.ignore.split(",") if p)
    subject = [
        o for o in sc.objects if prefixes and o.name.startswith(prefixes) and o.type == "MESH"
    ]
    found = {"collision": [], "turn": [], "roll": [], "hidden": []}
    worst = {"clearance": math.inf, "turn": 0.0, "roll": 0.0}
    allowed = frame_set(a.allow_turn)
    prev, prev_cam, cuts = None, None, 0
    for f in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        cam = marker_camera(sc, f)
        if cam is not prev_cam:  # a cut: no turn is measured across it
            prev, cuts = None, cuts + (prev_cam is not None)
            prev_cam = cam
        m = cam.matrix_world
        pos = m.translation
        fwd = (m.to_3x3() @ Vector((0, 0, -1))).normalized()
        right = (m.to_3x3() @ Vector((1, 0, 0))).normalized()
        for d in DIRS:
            hit, loc, _n, _i, ob, _m = sc.ray_cast(dg, pos, d, distance=a.clearance)
            if hit and ignore and ob.name.startswith(ignore):
                continue
            if hit:
                found["collision"].append(f)
                worst["clearance"] = min(worst["clearance"], (loc - pos).length)
                break
        if prev is not None:
            turn = math.degrees(prev.angle(fwd, 0.0))
            worst["turn"] = max(worst["turn"], turn)
            if turn > a.max_turn and f not in allowed:
                found["turn"].append(f)
        prev = fwd
        roll = abs(math.degrees(math.asin(max(-1.0, min(1.0, right.z)))))
        worst["roll"] = max(worst["roll"], roll)
        if roll > a.max_roll:
            found["roll"].append(f)
        if subject:
            # a subject bigger than the frame has no corner inside it: look down the view axis too
            hit, _l, _n, _i, ob, _m = sc.ray_cast(dg, pos, fwd)
            seen = bool(hit and ob.name.startswith(prefixes))
            for o in subject if not seen else ():
                for corner in o.bound_box:
                    v = world_to_camera_view(sc, cam, o.matrix_world @ Vector(corner))
                    if v.z > 0 and 0 <= v.x <= 1 and 0 <= v.y <= 1:
                        seen = True
                        break
                if seen:
                    break
            if not seen:
                found["hidden"].append(f)
    n = sc.frame_end - sc.frame_start + 1
    report = {k: ranges(v) for k, v in found.items()}
    report["frames"] = n
    report["worst"] = {k: (round(v, 2) if v != math.inf else None) for k, v in worst.items()}
    for k in ("collision", "turn", "roll", "hidden"):
        state = "OK" if not found[k] else ("WARN" if k == "hidden" else "FAIL")
        print(f"[camcheck] {state:4} {k}: {', '.join(report[k]) or 'none'}")
    report["cuts"] = cuts
    print(f"[camcheck] worst: {report['worst']} over {n} frames, {cuts} cut(s)")
    if a.json:
        json.dump(report, open(a.json, "w", encoding="utf-8"), indent=2)
    if found["collision"] or found["turn"] or found["roll"]:
        sys.exit(1)


main()
