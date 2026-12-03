#!/usr/bin/env python3
"""Bake physical motion into a scene: the subject drives, flies or glides; the camera keeps,
tracks or chases it; a handheld shake on top. Every frame keyed. motion.py does the physics.

python3 animate.py --scene build/scene.blend --rig vehicle --path pass_by --out anim/normal.blend \
    [--variant calm|normal|aggressive] [--camera keep|track|chase] [--shake handheld] [--seconds 6]
python3 animate.py --scene s.blend --rig drone --waypoints "0,-30,8;0,0,2;20,30,10" --out a.blend

The SUBJECT* objects are parented to an empty RIG_SUBJECT on their mark (where they were framed);
the paths in motion.PATHS are laid out from the camera and that mark, so the subject crosses the
composition that was chosen. Parts named *wheel* spin by distance / radius and the front ones
steer (vehicle); parts named *prop* spin with the throttle (drone). --forward is the axis the
model's front faces (-y for glTF and most Blender models). Writes <out>.motion.json for sound.py.
A path that ends on the mark (approach) gets half a second of stillness at the end.
Outside Blender it relaunches itself; the source .blend is never changed.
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
import motion  # noqa: E402

try:
    import bpy
    from mathutils import Euler, Quaternion, Vector
except ImportError:
    bpy = None


def args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scene", help="required outside Blender")
    ap.add_argument("--rig", choices=list(motion.RIGS), default="vehicle")
    ap.add_argument("--path", choices=motion.PATHS, default="pass_by")
    ap.add_argument("--waypoints", help="x,y,z;x,y,z;... in metres (instead of --path)")
    ap.add_argument("--variant", choices=list(motion.VARIANTS), default="normal")
    ap.add_argument("--camera", choices=["keep", "track", "chase"], default="keep")
    ap.add_argument("--shake", choices=list(motion.SHAKE), default="handheld")
    ap.add_argument("--seconds", type=float, help="default: the time the path takes")
    ap.add_argument("--forward", choices=list(motion.FORWARD), default="-y")
    ap.add_argument("--speed", type=float, help="top speed in m/s (default: the rig's, scaled)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


# ---------------------------------------------------------------- inside Blender


def bounds(obs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.empty_display_size = 0.2
    e.location = loc
    if parent:
        bpy.context.view_layer.update()
        e.parent = parent
        e.matrix_parent_inverse = parent.matrix_world.inverted()
    return e


def reparent(child, parent):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    child.matrix_world = mw


def key_all(ob, frames, locs=None, quats=None):
    ob.rotation_mode = "QUATERNION"
    for i, f in enumerate(frames):
        if locs is not None:
            ob.location = locs[i]
            ob.keyframe_insert("location", frame=f)
        if quats is not None:
            ob.rotation_quaternion = quats[i]
            ob.keyframe_insert("rotation_quaternion", frame=f)


def key_euler(ob, frames, eulers, order):
    ob.rotation_mode = order
    for f, e in zip(frames, eulers, strict=True):
        ob.rotation_euler = e
        ob.keyframe_insert("rotation_euler", frame=f)


def parts(subs, word):
    return [o for o in subs if word in o.name.lower() and o.type == "MESH"]


def inside_blender():
    a = args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    sc = bpy.context.scene
    subs = [o for o in sc.objects if o.name.startswith("SUBJECT")]
    if not subs:
        sys.exit("animate: no object named SUBJECT*; name the subject first")
    cam = sc.camera
    if cam is None:
        sys.exit("animate: the scene has no camera")
    roots = [o for o in subs if o.parent is None or not o.parent.name.startswith("SUBJECT")]
    lo, hi = bounds(subs)
    centre = (lo + hi) / 2
    size = max(hi.x - lo.x, hi.y - lo.y) if a.rig == "vehicle" else max(hi - lo)
    mark = Vector((centre.x, centre.y, lo.z if a.rig == "vehicle" else centre.z))
    fps = sc.render.fps / sc.render.fps_base
    cam_pos = tuple(cam.matrix_world.translation)
    cam_fwd = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    cam_aim = tuple(cam.matrix_world.translation + cam_fwd * (Vector(cam_pos) - centre).length)

    if a.waypoints:
        wps, v0, v1 = motion.parse_waypoints(a.waypoints), None, None
    else:
        wps, v0, v1 = motion.preset_path(a.path, cam_pos, tuple(mark), size, a.rig)
    tr = motion.trajectory(wps, a.rig, size, int(round(fps)), a.seconds, a.variant, a.speed, v0, v1)
    if a.seconds is None and v1 == 0.0:  # hold on the mark for half a second
        tr = motion.trajectory(wps, a.rig, size, int(round(fps)), tr["path_seconds"] + 0.5,
                               a.variant, a.speed, v0, v1)  # fmt: skip
    quats, extra = motion.attitude(tr, a.rig, a.forward, size)
    n = len(tr["pos"])
    frames = list(range(1, n + 1))
    sc.frame_start, sc.frame_end = 1, n

    rig = empty("RIG_SUBJECT", mark)
    for o in roots:
        reparent(o, rig)

    lateral = "X" if a.forward in ("-y", "+y") else "Y"
    sign = {"-y": 1, "+y": -1, "+x": 1, "-x": -1}[a.forward]
    if a.rig == "vehicle":
        fwd_axis = {
            "-y": Vector((0, -1, 0)),
            "+y": Vector((0, 1, 0)),
            "+x": Vector((1, 0, 0)),
            "-x": Vector((-1, 0, 0)),
        }[a.forward]
        for w in parts(subs, "wheel"):
            wlo, whi = bounds([w])
            pivot = empty(f"PIVOT_{w.name}", (wlo + whi) / 2, rig)
            reparent(w, pivot)
            front = ((wlo + whi) / 2 - centre).dot(fwd_axis) > 0
            radius = max(whi.z - wlo.z, 1e-3) / 2
            eul = []
            for i in range(n):
                spin = sign * tr["dist"][i] / radius
                steer = extra["steer"][i] if front else 0.0
                eul.append((spin, 0.0, steer) if lateral == "X" else (0.0, spin, steer))
            key_euler(pivot, frames, eul, "XYZ" if lateral == "X" else "YXZ")
    if a.rig == "drone":
        for p in parts(subs, "prop"):
            plo, phi = bounds([p])
            pivot = empty(f"PIVOT_{p.name}", (plo + phi) / 2, rig)
            reparent(p, pivot)
            key_euler(pivot, frames, [(0.0, 0.0, ang) for ang in extra["prop_angle"]], "XYZ")

    # the rig is keyed last: pivots above were parented while it still sat at rest on the mark
    key_all(rig, frames, [tuple(p) for p in tr["pos"]], quats)

    cpos, caim = motion.camera_path(tr, a.camera, cam_pos, cam_aim, size)
    amount = motion.VARIANTS[a.variant][1]
    style = "vehicle" if a.camera == "chase" and a.shake == "handheld" else a.shake
    jitter = motion.shake(n, fps, style, amount, a.seed)
    if a.camera != "keep" or style != "none":
        cam.animation_data_clear()
        base = cam.matrix_world.to_quaternion()
        locs, qs = [], []
        for i in range(n):
            p = Vector(cpos[i])
            q = (Vector(caim[i]) - p).to_track_quat("-Z", "Y") if a.camera != "keep" else base
            j = jitter[i]
            q = (
                q
                @ Euler(
                    (math.radians(j[0]), math.radians(j[1]), math.radians(j[2])), "XYZ"
                ).to_quaternion()
            )
            locs.append(tuple(p))
            qs.append(tuple(q))
        cam.parent = None
        key_all(cam, frames, locs, [Quaternion(q) for q in qs])
    if cam.data.dof.use_dof:
        cam.data.dof.focus_object = rig  # focus rides with the subject

    data = motion.motion_data(tr, cpos, caim, extra)
    summary = {
        "rig": a.rig,
        "path": "waypoints" if a.waypoints else a.path,
        "variant": a.variant,
        "camera": a.camera,
        "shake": style,
        "frames": n,
        "fps": fps,
        "top_speed": round(max(tr["speed"]), 3),
        "path_length": tr["path_length"],
        "closest_frame": data["closest_frame"] + 1,
        "size": round(size, 3),
    }
    sc["bcf_motion"] = json.dumps(summary)
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(os.path.splitext(out)[0] + ".motion.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, **data}, f)
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print(
        f"[animate] {a.rig} {summary['path']} ({a.variant}): {n} frames, {tr['path_length']:.1f} m, "
        f"top {summary['top_speed']:.1f} m/s, camera {a.camera} + {style}, closest at frame {summary['closest_frame']}"
    )
    print(f"saved {out}")


def main():
    a = args()
    if not a.scene or not os.path.exists(a.scene):
        sys.exit("--scene: a .blend with SUBJECT* objects and a camera")
    if a.waypoints:
        motion.parse_waypoints(a.waypoints)  # fail before Blender starts
    import blenderbin

    argv = sys.argv[1:]
    i = argv.index("--scene")
    argv = argv[:i] + argv[i + 2 :]
    out = os.path.abspath(a.out)
    j = argv.index("--out")
    argv[j + 1] = out
    cmd = [blenderbin.require(), "-b", os.path.abspath(a.scene), "--python-exit-code", "1",
           "-P", os.path.abspath(__file__), "--", *argv]  # fmt: skip
    p = subprocess.run(cmd, capture_output=True, text=True)
    for ln in (p.stdout + p.stderr).splitlines():
        if ln.startswith(("[animate]", "saved", "animate", "Error", "Traceback")) or p.returncode:
            print(ln)
    if p.returncode or not os.path.exists(out):
        sys.exit(f"animate failed on {a.scene}")


if __name__ == "__main__":
    import clierr

    clierr.run(inside_blender if bpy is not None else main, __file__)
