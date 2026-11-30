"""ASCENT — a rocket launch at dawn, from the pad to the edge of space, in one shot.

ASCENT blockout: a motion and camera reference for Seedance, not a finished animation.

blender -b --factory-startup -P examples/blockouts/ascent.py -- --out ascent.blend

30 s, 16:9, 24 fps, 1280x720. One continuous camera move, no cuts, eased relative to the subject
of each beat (pad, rocket, first stage), with the view direction slerped between targets.

Beats (seconds):
  0-4    skim the sea toward the pad at dawn, rise to the tower walkway
  4-8    pass the technician, climb along the rocket body between the tower beams; access arm swings
  8-12   pull back and aside: ignition, smoke engulfs the pad, lift-off past the tower
  12-19  chase the climbing rocket from below and to the side
  19-22  punch up through the cloud layer beside it
  22-26  arc around above the clouds: stage separation, second stage lights and pulls away
  26-30  follow the first stage as it flips 180 degrees and opens its fins, passing the lens
Object prefixes: TECH (technician proxy), BOOSTER, UPPER, FLAME, SMOKE, CLOUD, TOWER, PAD.
"""

import math
import os
import random
import sys

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "../../.claude/skills/blender-cinema/scripts"
    ),
)
import bpy  # noqa: E402
import camrig  # noqa: E402
from camrig import Beat  # noqa: E402
from mathutils import Vector  # noqa: E402

FPS, END = 24, 720
ACCEL = 12.0  # m/s^2 after lift-off
LIFTOFF, SEP = 10.0, 22.0
STAGE1, STAGE2 = 46.0, 24.0  # lengths (m)
R = 1.85  # rocket radius


def sec(s):
    return int(round(s * FPS)) + 1


def t_of(f):
    return (f - 1) / FPS


def mat(name, rgb, rough=0.6, emit=0.0, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*rgb, 1)
    return m


def box(name, loc, size, material, parent=None, rot=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name, o.scale = name, size
    if rot:
        o.rotation_euler = rot
    o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def cyl(name, loc, radius, depth, material, parent=None, verts=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def sphere(name, loc, radius, material, parent=None):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=loc)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def empty(sc, name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    sc.collection.objects.link(e)
    e.location, e.parent = loc, parent
    return e


def key(ob, frame, loc=None, rot=None, scale=None):
    if loc is not None:
        ob.location = loc
        ob.keyframe_insert("location", frame=frame)
    if rot is not None:
        ob.rotation_euler = rot
        ob.keyframe_insert("rotation_euler", frame=frame)
    if scale is not None:
        ob.scale = scale
        ob.keyframe_insert("scale", frame=frame)


# --- trajectories (positions of the stack's base) ----------------------------------------------
def stack_at(t):
    """Base of the full stack until separation: vertical, then a gentle pitch downrange (+X)."""
    if t <= LIFTOFF:
        return Vector((0.0, 0.0, 0.0))
    u = t - LIFTOFF
    x = 0.9 * max(0.0, t - 14.0) ** 2
    return Vector((x, 0.0, 0.5 * ACCEL * u * u))


def velocity(t, dt=0.05):
    return (stack_at(t + dt) - stack_at(t - dt)) / (2 * dt)


def upper_at(t):
    """Base of the second stage: rides on the stack, then burns harder after separation."""
    if t <= SEP:
        return stack_at(t) + Vector((0, 0, STAGE1))
    u = t - SEP
    v = velocity(SEP)
    return stack_at(SEP) + Vector((0, 0, STAGE1)) + v * u + Vector((6, 0, 22)) * u * u * 0.5


def booster_center(t):
    """Centre of the first stage: rides the stack, then coasts up under gravity."""
    if t <= SEP:
        return stack_at(t) + Vector((0, 0, STAGE1 / 2))
    u = t - SEP
    v = velocity(SEP)
    return stack_at(SEP) + Vector((0, 0, STAGE1 / 2)) + v * u + Vector((-3, 0, -9.8)) * u * u * 0.5


def pitch(t):
    v = velocity(min(t, SEP))
    return math.atan2(v.x, max(v.z, 1e-3)) if t > LIFTOFF else 0.0


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, 1, END
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    w = bpy.data.worlds.new("sky")
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    for s, col in (
        (0, (0.55, 0.42, 0.36)),
        (16, (0.40, 0.42, 0.52)),
        (21, (0.14, 0.22, 0.42)),
        (30, (0.04, 0.07, 0.18)),
    ):
        bg.inputs[0].default_value = (*col, 1)  # dawn haze -> deep blue high up
        bg.inputs[0].keyframe_insert("default_value", frame=sec(s))
    sc.world = w
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.rotation_euler = Vector((-1.0, 0.35, -0.16)).to_track_quat("-Z", "Y").to_euler()
    sun.data.energy, sun.data.angle, sun.data.color = 4.0, math.radians(2), (1.0, 0.72, 0.5)

    rnd = random.Random(11)
    sea = mat("sea", (0.02, 0.07, 0.11), rough=0.08)
    concrete = mat("concrete", (0.42, 0.41, 0.39), rough=0.85)
    steel = mat("tower_steel", (0.48, 0.12, 0.08), rough=0.6, metal=0.3)  # rust-red service tower
    grey = mat("proxy_grey", (0.45, 0.45, 0.45))
    white = mat("rocket_white", (0.85, 0.85, 0.84), rough=0.35)
    black = mat("rocket_black", (0.03, 0.03, 0.03), rough=0.4)
    flame = mat("flame", (1.0, 0.55, 0.18), emit=25.0)
    smoke = mat("smoke", (0.78, 0.76, 0.74), rough=1.0)
    cloud = mat("cloud", (0.92, 0.92, 0.94), rough=1.0)

    bpy.ops.mesh.primitive_plane_add(size=40000, location=(0, 0, -6))
    bpy.context.object.name = "SEA"
    bpy.context.object.data.materials.append(sea)
    box("PAD", (0, 0, -3), (80, 80, 6), concrete)
    box("PAD_trench", (22, 0, -0.5), (30, 9, 1.2), black)

    # service tower: rust-red lattice beside the rocket, with a walkway and an access arm
    tx, half, top = -11.0, 2.0, 84.0
    for cx in (tx - half, tx + half):
        for cy in (-half, half):
            box(f"TOWER_col{cx:.0f}{cy:.0f}", (cx, cy, top / 2), (0.45, 0.45, top), steel)
    for i, z in enumerate(range(5, int(top), 5)):
        box(f"TOWER_beamx{i}a", (tx, -half, z), (2 * half, 0.3, 0.3), steel)
        box(f"TOWER_beamx{i}b", (tx, half, z), (2 * half, 0.3, 0.3), steel)
        box(f"TOWER_beamy{i}a", (tx - half, 0, z), (0.3, 2 * half, 0.3), steel)
        box(f"TOWER_beamy{i}b", (tx + half, 0, z), (0.3, 2 * half, 0.3), steel)
    box("TOWER_walkway", (tx, 0, 39.9), (7, 7, 0.2), steel)
    box("TOWER_rail", (tx + 3.4, 0, 40.5), (0.08, 7, 1.0), steel)
    pivot = empty(sc, "TOWER_arm_pivot", (tx + half, 0, 60))
    box("TOWER_arm", (3.5, 0, 0), (7.1, 1.6, 2.4), steel, pivot)
    key(pivot, 1, rot=(0, 0, 0))
    key(pivot, sec(6.2), rot=(0, 0, 0))
    key(pivot, sec(8.0), rot=(0, 0, math.radians(80)))  # swings away from the camera side

    # technician on the walkway: grey proxy, looks up, then walks back to the tower
    tech = empty(sc, "TECH", (tx + 2.6, -1.5, 40.0))
    cyl("TECH_body", (0, 0, 0.75), 0.22, 1.1, grey, tech)
    head = sphere("TECH_head", (0, 0, 1.55), 0.14, grey, tech)
    box("TECH_arm_l", (0, -0.3, 0.95), (0.1, 0.1, 0.6), grey, tech)
    box("TECH_arm_r", (0, 0.3, 0.95), (0.1, 0.1, 0.6), grey, tech)
    key(head, 1, loc=(0, 0, 1.55))
    key(head, sec(4.5), loc=(0, 0, 1.55))
    key(head, sec(5.5), loc=(-0.06, 0, 1.58))  # tips her head back: looks up the rocket
    for i, s in enumerate((6.0, 6.4, 6.8, 7.2, 7.6, 8.0)):  # walks back, a small bob per step
        key(tech, sec(s), loc=(tx + 2.6 - 0.45 * i, -1.5, 40.0 + (0.04 if i % 2 else 0)))

    # first stage (BOOSTER, origin at its centre so it can flip) and second stage (UPPER)
    booster = empty(sc, "BOOSTER")
    cyl("BOOSTER_body", (0, 0, -3), R, STAGE1 - 6, white, booster)
    cyl("BOOSTER_interstage", (0, 0, STAGE1 / 2 - 3), R, 6, black, booster)
    for i in range(4):  # grid fins at the top, folded flat until 26 s
        a = i * math.pi / 2
        fin = box(f"BOOSTER_fin{i}", (math.cos(a) * (R + 0.6), math.sin(a) * (R + 0.6), STAGE1 / 2 - 2),
                  (1.2, 0.15, 1.6), black, booster, rot=(0, 0, a))  # fmt: skip
        key(fin, 1, scale=(0.05, 1, 1))
        key(fin, sec(25.5), scale=(0.05, 1, 1))
        key(fin, sec(27.0), scale=(1, 1, 1))
    for i in range(4):  # landing legs folded on the side
        a = i * math.pi / 2 + math.pi / 4
        box(
            f"BOOSTER_leg{i}",
            (math.cos(a) * R, math.sin(a) * R, -STAGE1 / 2 + 6),
            (0.3, 0.3, 11),
            black,
            booster,
        )
    plume = bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=R * 1.1, radius2=R * 0.2, depth=1,
                                            location=(0, 0, -STAGE1 / 2 - 0.5))  # fmt: skip
    plume = bpy.context.object
    plume.name, plume.parent = "FLAME_booster", booster
    plume.data.materials.append(flame)
    plume.data.transform(__import__("mathutils").Matrix.Translation((0, 0, -0.5)))  # top at origin
    plume.location = (0, 0, -STAGE1 / 2)
    for s, length in (
        (0, 0.01),
        (9.0, 0.01),
        (9.4, 10),
        (11, 28),
        (16, 45),
        (21.8, 45),
        (22.0, 0.01),
    ):
        key(plume, sec(s), scale=(1, 1, length))

    upper = empty(sc, "UPPER")
    cyl("UPPER_body", (0, 0, STAGE2 / 2 - 4), R, STAGE2 - 8, white, upper)
    bpy.ops.mesh.primitive_cone_add(
        vertices=24, radius1=R, radius2=0.25, depth=8, location=(0, 0, STAGE2 - 4)
    )
    bpy.context.object.name, bpy.context.object.parent = "UPPER_fairing", upper
    bpy.context.object.data.materials.append(white)
    bpy.ops.mesh.primitive_cone_add(
        vertices=24, radius1=R * 0.7, radius2=R * 0.1, depth=1, location=(0, 0, -0.5)
    )
    up_flame = bpy.context.object
    up_flame.name, up_flame.parent = "FLAME_upper", upper
    up_flame.data.materials.append(flame)
    for s, length in ((0, 0.01), (22.6, 0.01), (23.0, 14), (30, 22)):
        key(up_flame, sec(s), scale=(1, 1, length))

    for f in list(range(1, END + 1, 3)) + [END]:
        t = t_of(f)
        p = pitch(t)
        key(upper, f, loc=upper_at(t), rot=(0, p, 0))
        flip = 0.0 if t < 23.0 else min(1.0, (t - 23.0) / 4.0)
        flip = flip * flip * (3 - 2 * flip)
        key(booster, f, loc=booster_center(t), rot=(0, p + math.pi * flip, 0))

    # smoke: billows at the pad from ignition, then a column left behind as the rocket climbs
    for i in range(16):
        a = i / 16 * 2 * math.pi
        puff = sphere(f"SMOKE_pad{i:02d}", (0, 0, 0), 1.0, smoke)
        d = rnd.uniform(18, 40)
        key(puff, 1, loc=(0, 0, 0), scale=(0.01,) * 3)
        key(puff, sec(9.3), loc=(0, 0, 0), scale=(0.01,) * 3)
        key(
            puff,
            sec(11.5),
            loc=(math.cos(a) * d, math.sin(a) * d, 8),
            scale=(rnd.uniform(16, 24),) * 3,
        )
        key(
            puff,
            sec(20),
            loc=(math.cos(a) * d * 1.8, math.sin(a) * d * 1.8, 22),
            scale=(rnd.uniform(30, 42),) * 3,
        )
    for i, h in enumerate(range(30, 900, 28)):
        th = LIFTOFF + math.sqrt(h / (0.5 * ACCEL))
        c = stack_at(th) + Vector((0, 0, 0))
        trail = sphere(f"SMOKE_trail{i:02d}", (c.x, 0, h), 1.0, smoke)
        key(trail, 1, scale=(0.01,) * 3)
        key(trail, max(1, sec(th) - 1), scale=(0.01,) * 3)
        key(trail, sec(th + 0.6), scale=(8, 8, 14))
        key(trail, END, scale=(18, 18, 24))

    # the cloud layer the rocket punches through (520-560 m)
    for i in range(140):
        x, y = rnd.uniform(-900, 900), rnd.uniform(-900, 900)
        c = sphere(f"CLOUD{i:03d}", (x, y, rnd.uniform(515, 545)), 1.0, cloud)
        c.scale = (rnd.uniform(40, 110), rnd.uniform(40, 110), rnd.uniform(10, 18))
    return sc


def camera(sc):
    cd = bpy.data.cameras.new("CAM")
    cd.sensor_fit, cd.sensor_width, cd.clip_end = "HORIZONTAL", 36, 60000
    cam = bpy.data.objects.new("CAM", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    rocket, stage1 = stack_at, booster_center  # anchors: functions of time (seconds)
    tech_head = (-11 + 2.6, -1.5, 41.6)
    beats = [
        Beat(0.0, (None, (-260, -300, 3)), (None, (-11, 0, 45)), 30),  # low over the sea
        Beat(4.5, (None, (-13.0, -8.0, 42.0)), (None, tech_head), 50),  # the technician
        Beat(8.0, (rocket, (5.5, -6.5, 62)), (rocket, (0, 0, 58)), 26),  # up the rocket body
        Beat(11.5, (None, (60, -100, 20)), (rocket, (0, 0, 30)), 30),  # ignition, lift-off
        Beat(15.0, (rocket, (32, -48, -28)), (rocket, (0, 0, 45)), 32),  # chase
        Beat(19.5, (rocket, (20, -32, -12)), (rocket, (0, 0, 55)), 30),  # through the clouds
        Beat(22.5, (stage1, (30, -20, 26)), (stage1, (0, 0, 23)), 30),  # separation
        Beat(26.0, (stage1, (34, -60, 8)), (stage1, (0, 0, 0)), 30),  # the flip
        Beat(30.0, (stage1, (9, -24, -30)), (stage1, (0, 0, -18)), 24),  # fins, horizon
    ]
    camrig.bake(cam, beats, fps=FPS, end=END)


def main():
    out = sys.argv[sys.argv.index("--out") + 1]
    sc = build()
    camera(sc)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
    print(f"built {out}: {len(sc.objects)} objects, frames 1-{END}")


main()
