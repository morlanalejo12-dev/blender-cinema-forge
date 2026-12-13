#!/usr/bin/env python3
"""Scenes built to be animated: three depth layers, hard budgets, clean silhouettes.

python3 build_scene.py --archetype product_void --out scene.blend [--detail simple|rich] [--brief brief.json]

simple (default): flat albedo, no textures, no scatter or displacement, the budget in
budget.py and >= 0.25 value contrast between bg, mid and subject. Over budget or under
contrast, the build fails and nothing is saved. rich: the full template scene, no budget.
Subject objects are named SUBJECT* so still.py --mask can isolate them.
Outside Blender it relaunches itself; inside Blender it builds and saves.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(SKILL, "templates"))
import budget  # noqa: E402
import timing  # noqa: E402

try:
    import bpy
    from mathutils import Vector
except ImportError:
    bpy = None

RICH = {
    "product_void": "product_turntable",
    "interior_corridor": "sci_fi_corridor",
    "landscape_layer": "landscape_establishing",
}
ASPECT_RES = {
    "16:9": "1920x1080",
    "9:16": "1080x1920",
    "1:1": "1440x1440",
    "4:5": "1440x1800",
    "2.39:1": "1920x804",
    "21:9": "1920x822",
}
MESHY = {"MESH", "CURVE", "SURFACE", "META", "FONT"}
# (lens mm, fill) for the archetypes framed by the solver; the others keep a fixed camera.
FRAMING = {"product_void": (50, 0.5), "portrait_stage": (85, 0.55), "abstract_loop": (50, 0.6)}
IMPORTERS = {  # extension -> candidate operators, the first one this Blender has wins
    ".glb": ("import_scene.gltf",),
    ".gltf": ("import_scene.gltf",),
    ".obj": ("wm.obj_import", "import_scene.obj"),
    ".fbx": ("import_scene.fbx",),
    ".stl": ("wm.stl_import", "import_mesh.stl"),
    ".ply": ("wm.ply_import", "import_mesh.ply"),
    ".usd": ("wm.usd_import",),
    ".usda": ("wm.usd_import",),
    ".usdc": ("wm.usd_import",),
    ".usdz": ("wm.usd_import",),
}


# Linear albedo per depth layer; budget.check_layers needs >= 0.25 value between neighbours.
PALETTE = {
    "product_void": {
        "bg": (0.08, 0.08, 0.085),
        "mid": (0.30, 0.30, 0.31),
        "subject": (0.75, 0.74, 0.72),
    },
    "portrait_stage": {
        "bg": (0.05, 0.05, 0.06),
        "mid": (0.25, 0.24, 0.23),
        "subject": (0.70, 0.62, 0.55),
    },
    "interior_corridor": {
        "bg": (0.80, 0.70, 0.55),
        "mid": (0.20, 0.21, 0.22),
        "subject": (0.70, 0.66, 0.60),
    },
    "landscape_layer": {
        "bg": (0.04, 0.05, 0.07),
        "mid": (0.20, 0.22, 0.15),
        "subject": (0.70, 0.68, 0.64),
    },
    "abstract_loop": {
        "bg": (0.02, 0.02, 0.025),
        "mid": (0.25, 0.25, 0.27),
        "subject": (0.80, 0.78, 0.74),
    },
}


# ---------------------------------------------------------------- builders (inside Blender)


def obj(op, name, mat, **kw):
    op(**kw)
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.materials.append(mat)
    return ob


def frame_subject(k, lens, fill, elevation_deg=8.0, azimuth_deg=0.0):
    """Camera that frames all SUBJECT* objects at `fill` of the frame height (framing.py)."""
    import framing

    bpy.context.view_layer.update()  # matrix_world is stale after scale/rotation edits
    pts = [
        o.matrix_world @ Vector(c)
        for o in bpy.data.objects
        if o.name.startswith("SUBJECT")
        for c in o.bound_box
    ]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    center, h = (lo + hi) / 2, hi.z - lo.z
    w = max(hi.x - lo.x, hi.y - lo.y)  # widest footprint, so a wide subject is not cut
    r = bpy.context.scene.render
    d = max(
        framing.distance_for_framing(h, lens, fill, 36, r.resolution_x, r.resolution_y),
        (w / fill) * lens / framing.horizontal_sensor(36, r.resolution_x, r.resolution_y),
    )
    el, az = math.radians(elevation_deg), math.radians(azimuth_deg)
    loc = (
        center
        + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * d
    )
    return k.camera(tuple(loc), tuple(center), lens=lens, fstop=5.6, focus=d)


def product_void(k):
    L = PALETTE["product_void"]
    k.world_color((0.02, 0.02, 0.022))
    obj(bpy.ops.mesh.primitive_plane_add, "FLOOR", k.material("bg", L["bg"], rough=0.6), size=30)
    obj(
        bpy.ops.mesh.primitive_cylinder_add,
        "PLINTH",
        k.material("mid", L["mid"], rough=0.5),
        vertices=64,
        radius=0.6,
        depth=0.3,
        location=(0, 0, 0.15),
    )
    s = obj(
        bpy.ops.mesh.primitive_cube_add,
        "SUBJECT",
        k.material("subject", L["subject"], rough=0.35),
        location=(0, 0, 0.75),
    )
    s.scale = (0.25, 0.25, 0.45)
    k.mod(s, "BEVEL", width=0.04, segments=4)
    k.area("KEY", (-2.5, -2.0, 2.5), (0, 0, 0.7), 300, (1.5, 1.5), 5600)
    k.area("RIM", (2.0, 1.8, 1.8), (0, 0, 0.7), 250, (0.4, 1.6), 6500)
    k.area("FILL", (2.5, -2.5, 1.0), (0, 0, 0.7), 60, (2.0, 2.0), 6000)
    frame_subject(k, *FRAMING["product_void"])
    return L


def portrait_stage(k):
    L = PALETTE["portrait_stage"]
    k.world_color((0.01, 0.01, 0.012))
    obj(
        bpy.ops.mesh.primitive_plane_add,
        "BACKDROP",
        k.material("bg", L["bg"], rough=0.9),
        size=10,
        location=(0, 3, 3),
        rotation=(math.radians(90), 0, 0),
    )
    obj(
        bpy.ops.mesh.primitive_cylinder_add,
        "STAGE",
        k.material("mid", L["mid"], rough=0.6),
        vertices=64,
        radius=1.2,
        depth=0.2,
        location=(0, 0, 0.1),
    )
    skin = k.material("subject", L["subject"], rough=0.5)
    t = obj(
        bpy.ops.mesh.primitive_cylinder_add,
        "SUBJECT_torso",
        skin,
        vertices=48,
        radius=0.35,
        depth=1.0,
        location=(0, 0, 0.7),
    )
    k.mod(t, "BEVEL", width=0.12, segments=6)
    obj(
        bpy.ops.mesh.primitive_uv_sphere_add,
        "SUBJECT_head",
        skin,
        radius=0.22,
        location=(0, 0, 1.45),
    )
    k.area("KEY", (-1.8, -2.0, 2.4), (0, 0, 1.2), 250, (1.2, 1.2), 5200)
    k.area("FILL", (2.2, -1.5, 1.4), (0, 0, 1.2), 50, (2.0, 2.0), 6000)
    k.area("RIM", (1.2, 2.0, 2.2), (0, 0, 1.3), 300, (0.4, 1.4), 4300)
    frame_subject(k, *FRAMING["portrait_stage"])
    return L


def interior_corridor(k):
    L = PALETTE["interior_corridor"]
    k.world_color((0.0, 0.0, 0.0))
    walls = k.material("mid", L["mid"], rough=0.5)
    for name, loc, rot, size in (
        ("FLOOR", (0, 8, 0), (0, 0, 0), (3, 16)),
        ("CEILING", (0, 8, 3), (math.radians(180), 0, 0), (3, 16)),
        ("WALL_L", (-1.5, 8, 1.5), (0, math.radians(90), 0), (3, 16)),
        ("WALL_R", (1.5, 8, 1.5), (0, math.radians(-90), 0), (3, 16)),
    ):
        p = obj(bpy.ops.mesh.primitive_plane_add, name, walls, size=1, location=loc, rotation=rot)
        p.scale = (size[0], size[1], 1)
    ribs = k.material("ribs", (0.04, 0.04, 0.045), rough=0.4)
    for side, x in (("L", -1.4), ("R", 1.4)):
        rib = obj(bpy.ops.mesh.primitive_cube_add, f"RIBS_{side}", ribs, location=(x, 1, 1.5))
        rib.scale = (0.08, 0.08, 1.5)
        k.mod(
            rib,
            "ARRAY",
            count=8,
            use_relative_offset=False,
            use_constant_offset=True,
            constant_offset_displace=(0, 2 / 0.08, 0),
        )  # offset is in local (scaled) units
    strip = obj(
        bpy.ops.mesh.primitive_cube_add,
        "STRIPS",
        k.material("strip", (0.2, 0.8, 0.9), emission=(0.2, 0.8, 0.9), strength=6),
        location=(0, 1, 2.97),
    )
    strip.scale = (0.04, 0.8, 0.02)
    k.mod(
        strip,
        "ARRAY",
        count=8,
        use_relative_offset=False,
        use_constant_offset=True,
        constant_offset_displace=(0, 2 / 0.8, 0),
    )  # local units: scale y 0.8
    obj(
        bpy.ops.mesh.primitive_plane_add,
        "DOOR",
        k.material("bg", L["bg"], emission=L["bg"], strength=1.5),
        size=2.4,
        location=(0, 15.95, 1.2),
        rotation=(math.radians(90), 0, 0),
    )
    s = obj(
        bpy.ops.mesh.primitive_cube_add,
        "SUBJECT",
        k.material("subject", L["subject"], rough=0.45),
        location=(0.3, 6, 0.45),
    )
    s.scale = (0.45, 0.45, 0.45)
    k.mod(s, "BEVEL", width=0.03, segments=3)
    for i, y in enumerate((3, 7, 11, 15)):
        k.area(f"CEIL_{i}", (0, y, 2.9), (0, y, 0), 120, (0.6, 1.5), 6000)
    k.camera((0.4, 0.4, 1.5), (0, 10, 1.2), lens=24, fstop=5.6, focus=6)
    return L


def landscape_layer(k):
    L = PALETTE["landscape_layer"]
    w = bpy.data.worlds.new("SKY")
    w.use_nodes = True
    sky = w.node_tree.nodes.new("ShaderNodeTexSky")
    for t in ("MULTIPLE_SCATTERING", "NISHITA", "HOSEK_WILKIE"):
        try:
            sky.sky_type = t
            break
        except TypeError:
            continue
    sky.sun_elevation = math.radians(6)
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    w.node_tree.links.new(sky.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.22  # 0.4 clipped 7.4% of the frame (sky)
    bpy.context.scene.world = w
    obj(
        bpy.ops.mesh.primitive_plane_add, "GROUND", k.material("mid", L["mid"], rough=0.9), size=400
    )
    hill = obj(
        bpy.ops.mesh.primitive_uv_sphere_add,
        "HILL",
        bpy.data.materials["mid"],
        radius=1,
        location=(-25, 40, -6),
    )
    hill.scale = (30, 20, 12)
    ridge = obj(
        bpy.ops.mesh.primitive_cone_add,
        "RIDGE",
        k.material("bg", L["bg"], rough=0.9),
        vertices=6,
        radius1=60,
        depth=35,
        location=(30, 180, 0),
    )
    ridge.scale = (2.5, 1, 1)
    obj(
        bpy.ops.mesh.primitive_cylinder_add,
        "SUBJECT_tower",
        k.material("subject", L["subject"], rough=0.6),
        vertices=48,
        radius=1.2,
        depth=12,
        location=(0, 20, 6),
    )
    obj(
        bpy.ops.mesh.primitive_cone_add,
        "SUBJECT_roof",
        k.material("roof", (0.08, 0.02, 0.02), rough=0.5),
        vertices=48,
        radius1=1.4,
        depth=2,
        location=(0, 20, 13),
    )
    k.sun("SUN", 6, 135, 3.0, kelvin=3500)
    k.sun("FILL", 40, -60, 0.4, kelvin=7500, angle_deg=10)
    k.camera((-14, -30, 6), (0, 20, 7), lens=50, fstop=8)
    return L


def abstract_loop(k):
    L = PALETTE["abstract_loop"]
    k.world_color(L["bg"])
    a = k.material("subject", L["subject"], rough=0.3, metal=0.6)
    obj(
        bpy.ops.mesh.primitive_cylinder_add,
        "PEDESTAL",
        k.material("mid", L["mid"], rough=0.6),
        vertices=64,
        radius=1.0,
        depth=0.2,
        location=(0, 0, 0.1),
    )
    obj(bpy.ops.mesh.primitive_uv_sphere_add, "SUBJECT_core", a, radius=0.3, location=(0, 0, 1.0))
    sc = bpy.context.scene
    # the rings loop every 48 frames, whatever the length of the shot
    for i, (r, tilt) in enumerate(((0.55, 0), (0.75, 50), (0.95, 100))):
        ring = obj(
            bpy.ops.mesh.primitive_torus_add,
            f"SUBJECT_ring{i}",
            a,
            major_radius=r,
            minor_radius=0.025,
            location=(0, 0, 1.0),
        )
        ring.rotation_euler = (math.radians(tilt), 0, 0)
        last = max(49, sc.frame_end + 1)
        for f, ang in ((1, 0.0), (last, 2 * math.pi * (last - 1) / 48)):  # 48-frame loop
            ring.rotation_euler.z = ang
            ring.keyframe_insert("rotation_euler", index=2, frame=f)
        for fc in getattr(ring.animation_data.action, "fcurves", []):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    k.area("KEY", (-2, -2.5, 3), (0, 0, 1), 300, (1.5, 1.5), 5600)
    k.area("RIM", (2, 2, 2), (0, 0, 1), 250, (0.5, 1.5), 4300)
    frame_subject(k, *FRAMING["abstract_loop"])
    return L


BUILDERS = {
    f.__name__: f
    for f in (product_void, portrait_stage, interior_corridor, landscape_layer, abstract_loop)
}


def bounds(obs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


def run_importer(ext, path):
    for name in IMPORTERS[ext]:
        mod, op = name.split(".")
        try:
            getattr(getattr(bpy.ops, mod), op)(filepath=path)
            return name
        except (AttributeError, RuntimeError, KeyError):
            continue
    sys.exit(f"--subject-file: this Blender has no importer for {ext}")


def import_subject(path):
    """Replace the SUBJECT* placeholder with the user's model: same footprint, same floor.
    The model is joined into one SUBJECT object and scaled uniformly so its largest
    dimension matches the placeholder's; empties, cameras and lights in the file are dropped."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in IMPORTERS:
        sys.exit(
            f"--subject-file: {ext or 'no extension'} not supported; use {', '.join(IMPORTERS)}"
        )
    if not os.path.exists(path):
        sys.exit(f"--subject-file: {path} not found")
    old = [o for o in bpy.data.objects if o.name.startswith("SUBJECT")]
    lo, hi = bounds(old)
    size, base = max(hi - lo), Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    for o in old:
        bpy.data.objects.remove(o, do_unlink=True)
    before = set(bpy.data.objects)
    run_importer(ext, path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    if not meshes:
        sys.exit(f"--subject-file: {os.path.basename(path)} has no mesh")
    for o in meshes:  # keep world transforms, drop the file's hierarchy
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    front = front_marker(new, meshes)
    for o in new:
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    sub = bpy.context.view_layer.objects.active
    sub.name = "SUBJECT"
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    lo, hi = bounds([sub])
    k = size / max(max(hi - lo), 1e-9)
    sub.scale = (k, k, k)
    lo, hi = bounds([sub])
    sub.location += base - Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    n_mat = len({s.material for s in sub.material_slots if s.material})
    if front is not None:  # survives the join; options.py reads it
        sub["bcf_front"] = front
        print(f"[subject] FRONT marker: the front faces azimuth {front:.0f} deg")
    print(
        f"[subject] {os.path.basename(path)}: {len(meshes)} mesh(es) joined, "
        f"scale {k:.4g}, {n_mat} material(s), outside the budget (the look is yours)"
    )
    return sub


def front_marker(new, meshes):
    """Azimuth (0 = -Y, +90 = +X) of an empty named FRONT* in the file, seen from the model's
    centre; None without one. Scale and position do not change a horizontal direction."""
    marker = next(
        (o for o in new if o.type == "EMPTY" and o.name.upper().startswith("FRONT")), None
    )
    if marker is None:
        return None
    lo, hi = bounds(meshes)
    d = marker.matrix_world.translation - (lo + hi) / 2
    if math.hypot(d.x, d.y) < 1e-6:
        return None
    return math.degrees(math.atan2(d.x, -d.y))


def scene_report(archetype, imported=None):
    sc = bpy.context.scene
    meshes = [o for o in sc.objects if o.type in MESHY and o is not imported]
    lights = [o for o in sc.objects if o.type == "LIGHT"]
    mats = {s.material for o in meshes for s in o.material_slots if s.material}
    tex = sum(
        1 for m in mats if m.node_tree for n in m.node_tree.nodes if n.type.startswith("TEX_")
    )
    forbidden = [
        f"{o.name}.{m.type}"
        for o in meshes
        for m in o.modifiers
        if m.type in budget.FORBIDDEN_MODIFIERS
    ]
    forbidden += [f"{o.name}.particles" for o in meshes if o.particle_systems]
    return len(meshes), len(mats), len(lights), tex, forbidden


def inside_blender():
    import scene_kit as k

    a = k.args(
        {
            "--archetype": {"required": True, "choices": list(BUILDERS)},
            "--detail": {"default": "simple"},
            "--subject-file": {"default": None},
            "--lens": {"type": float, "default": None},
        }
    )
    k.setup(a)
    layers = BUILDERS[a.archetype](k)
    imported = None
    if a.subject_file:
        imported = import_subject(a.subject_file)
    if a.archetype in FRAMING and (imported or a.lens):  # re-solve for the real subject and lens
        for c in [o for o in bpy.data.objects if o.type == "CAMERA"]:
            bpy.data.objects.remove(c, do_unlink=True)
        lens, fill = FRAMING[a.archetype]
        frame_subject(k, a.lens or lens, fill)
    elif a.lens:  # fixed camera: same place, the operator's lens
        bpy.context.scene.camera.data.lens = a.lens
    n_obj, n_mat, n_light, tex, forbidden = scene_report(a.archetype, imported)
    n_obj += 1 if imported else 0  # the subject still counts as one object
    cap = budget.ARCHETYPES[a.archetype]
    print(
        f"[budget] {a.archetype}: {n_obj}/{cap['objects']} objects, {n_mat}/{cap['materials']} "
        f"materials, {n_light}/{cap['lights']} lights"
    )
    vals = ", ".join(f"{name} {budget.value(rgb):.2f}" for name, rgb in layers.items())
    print(f"[layers] {vals}")
    errs = budget.check_budget(
        a.archetype, n_obj, n_mat, n_light, tex, forbidden
    ) + budget.check_layers(layers)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        sys.exit(1)
    bpy.ops.wm.save_as_mainfile(filepath=a.out)
    print(f"built {a.archetype} (simple) -> {a.out}")


# ---------------------------------------------------------------- launcher (plain python3)


def launch():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--archetype", required=True, choices=list(budget.ARCHETYPES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--detail", choices=["simple", "rich"], default="simple")
    ap.add_argument("--brief", help="brief.json from intake.py; sets the aspect")
    ap.add_argument("--res")
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--frames", type=int, help="default: the brief's duration, or 96")
    ap.add_argument("--fps", default="24", help="24, 25, 24000/1001, ...")
    ap.add_argument("--lens", type=float, help="mm; default the archetype's lens")
    ap.add_argument(
        "--subject-file",
        help="your model (.glb .gltf .obj .fbx .stl .ply .usd*) replaces the placeholder subject",
    )
    a = ap.parse_args()
    if a.subject_file and os.path.splitext(a.subject_file)[1].lower() not in IMPORTERS:
        sys.exit(f"--subject-file: use one of {', '.join(IMPORTERS)}")
    if a.subject_file and not os.path.exists(a.subject_file):
        sys.exit(f"--subject-file: {a.subject_file} not found")
    if a.subject_file and a.detail == "rich":
        sys.exit(
            "--subject-file works with --detail simple (the archetypes), not the rich templates"
        )

    res = a.res or "1920x1080"
    if a.brief and not a.res:
        try:
            res = ASPECT_RES[json.load(open(a.brief, encoding="utf-8"))["aspect"]]
        except (OSError, KeyError, ValueError) as e:
            sys.exit(
                f"cannot read the aspect from {a.brief} ({e}); run intake.py first or pass --res"
            )
    rate, n_frames = timing.parse_fps(a.fps), a.frames
    if n_frames is None and a.brief:
        n_frames = timing.frames(json.load(open(a.brief, encoding="utf-8"))["duration_s"], rate)
    if a.lens is not None and a.detail == "rich":
        sys.exit("--lens works with --detail simple; the rich templates have their own cameras")
    import blenderbin

    exe = blenderbin.require()
    if a.detail == "rich":
        t = RICH.get(a.archetype)
        if not t:
            sys.exit(f"no rich scene for {a.archetype}; use --detail simple (the default)")
        script, extra = os.path.join(SKILL, "templates", t, "scene.py"), []
    else:
        script, extra = (
            os.path.abspath(__file__),
            ["--archetype", a.archetype, "--detail", "simple"]
            + (["--subject-file", os.path.abspath(a.subject_file)] if a.subject_file else [])
            + ([f"--lens={a.lens}"] if a.lens else []),
        )
    tmp = os.path.abspath(a.out) + ".part.blend"  # a failed build leaves the earlier scene alone
    if os.path.exists(tmp):
        os.remove(tmp)
    cmd = [
        exe,
        "-b",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "-P",
        script,
        "--",
        "--out",
        tmp,
        "--res",
        res,
        "--samples",
        str(a.samples),
        "--frames",
        str(n_frames or 96),
        "--fps",
        timing.fps_str(rate),
        *extra,
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    for line in (p.stdout + p.stderr).splitlines():
        if line.startswith(
            (
                "[budget]",
                "[layers]",
                "[subject]",
                "FAIL",
                "built",
                "saved",
                "Error",
                "--subject",
                "Traceback",
            )
        ):
            print(line)
    if p.returncode or not os.path.exists(tmp):
        sys.exit(f"build failed for {a.archetype} ({a.detail}); fix the FAIL lines above")
    os.replace(tmp, a.out)
    if a.detail == "rich":
        print(f"built {a.archetype} (rich, template {RICH[a.archetype]}, no budget) -> {a.out}")


if __name__ == "__main__":
    import clierr

    clierr.run(inside_blender if bpy is not None else launch, __file__)
