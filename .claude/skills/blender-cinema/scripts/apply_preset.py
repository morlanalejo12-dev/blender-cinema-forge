#!/usr/bin/env python3
"""Apply camera / light / look presets to a scene. Headless.

python3 scripts/apply_preset.py --scene scene.blend --camera orbit_clean --light golden_hour
python3 scripts/apply_preset.py --scene scene.blend --look clean_commercial --target HERO --animate

Outside Blender it relaunches itself as `blender -b <scene> -P apply_preset.py -- ...`.
Names resolve to presets/<kind>/<name>.json; a path to a .json file also works.

Camera: lens, height_m, distance_m, dof_fstop; arc_deg + easing with --animate (orbit
around the target over the scene frame range). Lights: key / fill / rim with type, power,
kelvin, size_m (AREA), angle_deg (SUN disc size), elevation_deg, azimuth_deg (from the
camera side; defaults key 45, fill -60, rim 165). Missing LIGHTS collection is created.
--subject OBJ --fill 0.6 replaces the preset distance with framing.py: OBJ fills 60% of
the frame height at the preset lens. Without --subject the preset distance is used.
Attributes this Blender lacks are skipped and logged, never assumed.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys

try:
    import bpy
    from mathutils import Vector
except ImportError:  # plain python3: relaunch inside Blender
    bpy = None

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # framing.py
PRESETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "presets")
AZIMUTH = {"key": 45.0, "fill": -60.0, "rim": 165.0}
ELEVATION = {"key": 35.0, "fill": 15.0, "rim": 40.0}


def parse(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", help="required outside Blender")
    ap.add_argument("--camera")
    ap.add_argument("--light")
    ap.add_argument("--look")
    ap.add_argument("--target", help="object to frame; default: world origin")
    ap.add_argument("--animate", action="store_true", help="keyframe the camera arc")
    ap.add_argument("--subject", help="object to frame with the solver (framing.py)")
    ap.add_argument("--fill", type=float, help="fraction of frame height the subject fills")
    ap.add_argument("--out", help="save to this path instead of in place")
    return ap.parse_args(argv)


def load(kind, name):
    path = name if name.endswith(".json") else os.path.join(PRESETS, kind, f"{name}.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def put(owner, attr, value):
    if not hasattr(owner, attr):
        print(f"[skip] {attr}: not in this Blender")
        return False
    try:
        setattr(owner, attr, value)
        return True
    except (AttributeError, TypeError, ValueError) as e:
        print(f"[skip] {attr}: {e}")
        return False


def kelvin_rgb(k):
    """Tanner Helland blackbody fit, for Blenders without light.temperature."""
    t = k / 100.0
    r = 255.0 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = 99.47 * math.log(t) - 161.12 if t <= 66 else 288.12 * (t - 60) ** -0.0755
    b = 255.0 if t >= 66 else (0.0 if t <= 19 else 138.52 * math.log(t - 10) - 305.04)
    return tuple(min(max(c, 0.0), 255.0) / 255.0 for c in (r, g, b))


def aim(ob, target):
    ob.rotation_euler = (target - ob.location).to_track_quat("-Z", "Y").to_euler()


def target_point(name):
    if not name:
        return Vector((0.0, 0.0, 0.0))
    ob = bpy.data.objects[name]
    corners = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return sum(corners, Vector()) / 8


def camera_basis(sc, target):
    """Unit vector from target towards the camera, flattened to the ground plane."""
    if sc.camera:
        d = sc.camera.location - target
        d.z = 0
        if d.length > 1e-6:
            return d.normalized()
    return Vector((0.0, -1.0, 0.0))


def solve_distance(sc, cam, lens, subject, fill):
    """Camera-to-subject distance from framing.py so `subject` fills `fill` of the frame."""
    import framing

    ob = bpy.data.objects[subject]
    zs = [(ob.matrix_world @ Vector(c)).z for c in ob.bound_box]
    h = max(zs) - min(zs)
    r = sc.render
    if cam.data.sensor_fit == "VERTICAL":
        print("[warn] sensor_fit VERTICAL: solver assumes AUTO/HORIZONTAL on a landscape frame")
    d = framing.distance_for_framing(
        h, lens, fill, cam.data.sensor_width, r.resolution_x, r.resolution_y
    )
    print(f"solver: {subject} {h:.3f} m at {fill:.0%} of frame height -> {d:.3f} m")
    return d


def apply_camera(sc, p, target, animate, subject=None, fill=None):
    cam = sc.camera
    if cam is None:
        cam = bpy.data.objects.new("CAM_hero", bpy.data.cameras.new("CAM_hero"))
        sc.collection.objects.link(cam)
        sc.camera = cam
    base = camera_basis(sc, target)
    lens = p.get("lens", 50)
    put(cam.data, "lens", lens)
    dist, height = p.get("distance_m", 4.0), p.get("height_m", 1.4)
    if subject:
        dist = solve_distance(sc, cam, lens, subject, fill)
        dz = height - target.z
        flat = math.sqrt(max(dist * dist - dz * dz, 0.0))  # keep the 3D distance exact
        if dist < abs(dz):
            print(f"[warn] height {height} m is farther than the solved distance; camera above")
    else:
        print("[warn] no --subject: using the preset distance, framing not solved")
        flat = dist
    cam.parent = None
    cam.location = target + base * flat
    cam.location.z = height
    aim(cam, target)
    if "dof_fstop" in p:
        put(cam.data.dof, "use_dof", True)
        put(cam.data.dof, "aperture_fstop", p["dof_fstop"])
        put(cam.data.dof, "focus_distance", (cam.location - target).length)
    print(f"camera {p.get('name')}: {p.get('lens')}mm at {dist}m, h {height}m")

    arc = p.get("arc_deg", 0)
    if animate and arc:
        pivot = bpy.data.objects.get("CAM_pivot") or bpy.data.objects.new("CAM_pivot", None)
        if pivot.name not in sc.collection.all_objects:
            sc.collection.objects.link(pivot)
        if pivot.animation_data:
            pivot.animation_data_clear()
        pivot.location = target
        pivot.rotation_euler = (0, 0, 0)
        bpy.context.view_layer.update()  # matrix_world is stale until the depsgraph runs
        cam.parent = pivot
        cam.matrix_parent_inverse = pivot.matrix_world.inverted()
        half = math.radians(arc) / 2
        for frame, angle in ((sc.frame_start, -half), (sc.frame_end, half)):
            pivot.rotation_euler.z = angle
            pivot.keyframe_insert("rotation_euler", index=2, frame=frame)
        ease = "BEZIER" if p.get("easing", "ease_in_out") != "linear" else "LINEAR"
        for fc in getattr(pivot.animation_data.action, "fcurves", []):
            for k in fc.keyframe_points:
                k.interpolation = ease
        print(f"camera arc {arc} deg over {sc.frame_start}-{sc.frame_end}, {ease}")


def apply_light(sc, p, target):
    col = bpy.data.collections.get("LIGHTS")
    if col is None:
        col = bpy.data.collections.new("LIGHTS")
        sc.collection.children.link(col)
        print("created collection LIGHTS")
    base = camera_basis(sc, target)
    reach = (sc.camera.location - target).length if sc.camera else 5.0
    for role in ("key", "fill", "rim"):
        spec = p.get(role)
        if not spec:
            continue
        name = f"LGT_{role}"
        ob = bpy.data.objects.get(name)
        kind = spec.get("type", "AREA")
        if ob is None or ob.data.type != kind:
            ob = bpy.data.objects.new(name, bpy.data.lights.new(name, kind))
            col.objects.link(ob)
        az = math.radians(spec.get("azimuth_deg", AZIMUTH[role]))
        el = math.radians(spec.get("elevation_deg", ELEVATION[role]))
        flat = Vector(
            (
                base.x * math.cos(az) - base.y * math.sin(az),
                base.x * math.sin(az) + base.y * math.cos(az),
                0.0,
            )
        )
        d = spec.get("distance_m", reach)
        ob.location = target + flat * d * math.cos(el) + Vector((0, 0, d * math.sin(el)))
        aim(ob, target)
        put(ob.data, "energy", spec.get("power", 100))
        if kind == "AREA":
            put(ob.data, "shape", "RECTANGLE")
            put(ob.data, "size", spec.get("size_m", 1.0))
            put(ob.data, "size_y", spec.get("size_m", 1.0) * 1.5)
        if kind == "SUN" and "angle_deg" in spec:
            put(ob.data, "angle", math.radians(spec["angle_deg"]))
        if "kelvin" in spec:
            if not (
                put(ob.data, "use_temperature", True)
                and put(ob.data, "temperature", spec["kelvin"])
            ):
                put(ob.data, "color", kelvin_rgb(spec["kelvin"]))
        print(f"light {role}: {kind} {spec.get('power')} @ {spec.get('kelvin', '-')}K")
    if "hdri_rotation_deg" in p and sc.world and sc.world.node_tree:
        for n in sc.world.node_tree.nodes:
            if n.type == "MAPPING":
                n.inputs["Rotation"].default_value[2] = math.radians(p["hdri_rotation_deg"])
                print(f"hdri rotation {p['hdri_rotation_deg']} deg")


def apply_look(sc, p):
    vs = sc.view_settings
    put(vs, "view_transform", p.get("view_transform", "AgX"))
    put(vs, "look", p.get("look", "None"))
    put(vs, "exposure", p.get("exposure", 0.0))
    for fx in ("grain", "bloom", "vignette"):
        if fx in p:
            print(f"[skip] {fx}={p[fx]}: compositing effect, apply in comp")
    print(f"look {p.get('name')}: {vs.view_transform} / {vs.look}")


def main_blender(a):
    sc = bpy.context.scene
    target = target_point(a.target)
    if a.camera:
        if a.subject and not a.fill:
            sys.exit("--subject needs --fill (fraction of frame height, e.g. 0.6)")
        apply_camera(sc, load("camera", a.camera), target, a.animate, a.subject, a.fill)
    if a.light:
        apply_light(sc, load("light", a.light), target)
    if a.look:
        apply_look(sc, load("look", a.look))
    out = a.out or bpy.data.filepath
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print("saved", out)


def main():
    if bpy is not None:
        argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
        return main_blender(parse(argv))
    a = parse(sys.argv[1:])
    if not a.scene:
        sys.exit("--scene is required outside Blender")
    import blenderbin

    cmd = [
        blenderbin.require(),
        "-b",
        a.scene,
        "-P",
        os.path.abspath(__file__),
        "--",
        *sys.argv[1:],
    ]
    sys.exit(subprocess.run(cmd).returncode)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clierr  # noqa: E402

clierr.run(main, __file__)
