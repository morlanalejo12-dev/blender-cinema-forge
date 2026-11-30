"""RETAKE — last defender, four attackers, a planted bomb: a shooter highlight clip.

RETAKE blockout: a camera, staging and timing reference for Seedance, not a finished animation.

blender -b --factory-startup -P examples/blockouts/retake.py -- --out retake.blend

Check (cuts are detected from the markers; the bomb macro and the fast orbit are intended):
blender -b retake.blend -P camcheck.py -- --subject CT,T1,T2,T3,T4,BOMB --ignore CT,WPN,FX     --clearance 0.25 --allow-turn 201-209

30 s, 16:9, 24 fps, 1280x720. Seven shots cut on timeline markers (one camera each): free cam,
first-person POV with the weapon in view, third-person orbit, overhead spiral. Slow motion is
authored in the animation itself (the blockout timing is the final timing).

Colour ID: defender blue, attackers red, weapons yellow, the bomb magenta; the site in sandstone.
Object prefixes: CT (defender), T1-T4 (attackers), WPN, BOMB, FX (tracers, flash), SITE.
"""

import math
import os
import sys

import bpy
from mathutils import Vector

FPS, END = 24, 720
SHOTS = [
    ("S010", 0.0),
    ("S020", 3.5),
    ("S030", 8.0),
    ("S040", 12.5),
    ("S050", 17.0),
    ("S060", 22.0),
    ("S070", 28.0),
]
SITE_Z = 1.2  # A site platform height


def sec(s):
    return int(round(s * FPS)) + 1


def mat(name, rgb, rough=0.7, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*rgb, 1)
    return m


def box(name, loc, size, material, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name, o.scale = name, size
    o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def empty(sc, name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    sc.collection.objects.link(e)
    e.location, e.parent = loc, parent
    return e


def key(ob, s, loc=None, rot=None, scale=None, frame=None):
    f = frame or sec(s)
    if loc is not None:
        ob.location = loc
        ob.keyframe_insert("location", frame=f)
    if rot is not None:
        ob.rotation_euler = rot
        ob.keyframe_insert("rotation_euler", frame=f)
    if scale is not None:
        ob.scale = scale
        ob.keyframe_insert("scale", frame=f)


def show(ob, on_at, off_at=None):
    """Visible from on_at to off_at (seconds), hidden otherwise, in renders."""
    for f, hide in ((1, True), (sec(on_at), False)) + (((sec(off_at), True),) if off_at else ()):
        ob.hide_render = hide
        ob.keyframe_insert("hide_render", frame=f)
        ob.hide_viewport = hide
        ob.keyframe_insert("hide_viewport", frame=f)


def visible(ob, ranges):
    """Render-visible only inside the (start, end) second ranges."""
    edges = [(1, True)]
    for a, b in ranges:
        edges += [(sec(a), False), (sec(b), True)]
    for f, hide in sorted(edges, key=lambda e: e[0]):
        ob.hide_render = hide
        ob.keyframe_insert("hide_render", frame=f)


POV = [(3.5, 8.0), (12.5, 17.0), (22.0, 28.0)]
THIRD = [(0.0, 3.5), (8.0, 12.5), (17.0, 22.0), (28.0, 31.0)]


def person(sc, name, material, loc, yaw=0.0):
    """Proxy soldier, 1.8 m: origin at the feet, facing +Y before yaw."""
    root = empty(sc, name, loc)
    root.rotation_euler.z = yaw
    box(f"{name}_legs", (0, 0, 0.45), (0.34, 0.22, 0.9), material, root)
    box(f"{name}_torso", (0, 0, 1.2), (0.46, 0.28, 0.62), material, root)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.13, location=(0, 0, 1.65))
    h = bpy.context.object
    h.name, h.parent = f"{name}_head", root
    h.data.materials.append(material)
    box(f"{name}_arms", (0, 0.25, 1.3), (0.5, 0.45, 0.12), material, root)
    return root


def die(ob, s, fall=0.5, side=1):
    """Drop to the ground over `fall` seconds (slow motion = a longer fall)."""
    yaw = ob.rotation_euler.z
    key(ob, s, rot=(0, 0, yaw))
    key(ob, s + fall, rot=(side * math.radians(88), 0, yaw))


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, 1, END
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    w = bpy.data.worlds.new("noon")
    w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (
        0.55,
        0.68,
        0.85,
        1,
    )
    sc.world = w
    bpy.ops.object.light_add(
        type="SUN", rotation=(math.radians(35), math.radians(10), math.radians(40))
    )
    sun = bpy.context.object
    sun.data.energy, sun.data.angle, sun.data.color = 4.5, math.radians(1.5), (1.0, 0.93, 0.82)

    sand = mat("sand", (0.62, 0.50, 0.33), rough=0.95)
    stone = mat("sandstone", (0.74, 0.62, 0.45), rough=0.85)
    dark = mat("shadow_stone", (0.45, 0.37, 0.27), rough=0.9)
    crate = mat("crate_wood", (0.48, 0.36, 0.22), rough=0.8)
    door = mat("door_blue", (0.12, 0.28, 0.45), rough=0.6)
    blue, red = mat("ID_ct", (0.12, 0.30, 0.85)), mat("ID_t", (0.85, 0.12, 0.10))
    yellow, magenta = mat("ID_weapon", (0.95, 0.80, 0.10)), mat("ID_bomb", (0.80, 0.15, 0.75))

    # ground, the raised bombsite, ramp, long street, corner ledge, raised walkway, entrance arch, town
    box("SITE_ground", (0, -20, -0.05), (140, 160, 0.1), sand)
    box("SITE_platform", (0, 2, SITE_Z / 2), (22, 18, SITE_Z), stone)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-8, -10.5, SITE_Z / 2))
    ramp = bpy.context.object
    ramp.name, ramp.scale = "SITE_ramp", (6, 8, SITE_Z)
    ramp.rotation_euler.x = math.radians(-8)
    ramp.data.materials.append(stone)
    box("SITE_wall_w", (-12, 0, 2.5), (1.0, 26, 5), stone)  # west wall behind the corner ledge
    box("SITE_wall_n", (-3, 12, 2.5), (19, 1.0, 5), stone)  # north wall
    box("SITE_street_w", (-12, -40, 3.5), (1.2, 56, 7), stone)  # the long walled street
    box("SITE_street_e", (-3.5, -42, 3.5), (1.2, 52, 7), dark)
    box("SITE_street_doors", (-7.8, -66, 2.2), (7.2, 0.4, 4.4), door)
    box("SITE_street_cover", (-6.5, -32, 0.6), (1.4, 2.4, 1.2), crate)  # where T1 holds
    box("SITE_ledge", (-9.5, 9, 1.8), (2.4, 2.0, 1.2), stone)  # corner ledge
    box(
        "SITE_walkway", (11, -14, 2.0), (3.5, 18, 0.4), stone
    )  # raised walkway, higher than the site
    box("SITE_walkway_wall", (13, -14, 3.5), (0.6, 18, 3), dark)
    box("SITE_arch_l", (8, 12, 2.5), (1.2, 1.2, 5), stone)
    box("SITE_arch_r", (13, 12, 2.5), (1.2, 1.2, 5), stone)
    box("SITE_arch_top", (10.5, 12, 5.3), (6.2, 1.2, 0.8), stone)
    for i, (x, y, sx, sy, h) in enumerate(
        [
            (-30, 10, 16, 20, 9),
            (25, 20, 18, 14, 8),
            (-25, -20, 10, 30, 10),
            (22, -30, 14, 24, 7),
            (0, 30, 30, 12, 11),
            (-40, -60, 20, 20, 8),
        ]
    ):
        box(f"SITE_house{i}", (x, y, h / 2), (sx, sy, h), stone if i % 2 else dark)
    # crates on site: the default double stack the bomb sits by, and the box the CT jumps on
    box("SITE_crate_default_a", (-4, 5, SITE_Z + 0.6), (1.2, 1.2, 1.2), crate)
    box("SITE_crate_default_b", (-4, 5, SITE_Z + 1.8), (1.2, 1.2, 1.2), crate)
    box("SITE_crate_jump", (2.5, 4.5, SITE_Z + 0.45), (1.6, 1.6, 0.9), crate)
    box("SITE_crate_corner", (-6.5, 7.5, SITE_Z + 0.6), (1.2, 2.4, 1.2), crate)  # the wallbang box

    # the bomb, with a blinking LED that speeds up
    bomb = box("BOMB", (-2.2, 3.6, SITE_Z + 0.09), (0.32, 0.2, 0.18), magenta)
    led_m = mat("FX_led", (1.0, 0.05, 0.05), emit=0.0)
    box("BOMB_led", (-2.2, 3.49, SITE_Z + 0.2), (0.05, 0.02, 0.03), led_m)
    sock = next(n for n in led_m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs[
        "Emission Strength"
    ]
    t, period = 0.0, 1.0
    while t < 28.0:  # beeps accelerate toward the end
        for s, v in ((t, 40.0), (t + 0.08, 0.0)):
            sock.default_value = v
            sock.keyframe_insert("default_value", frame=sec(s))
        period = max(0.12, period * 0.93)
        t += period
    sock.default_value = 0.0
    sock.keyframe_insert("default_value", frame=sec(27.9))

    # the CT and the four terrorists
    ct = person(sc, "CT", blue, (10.5, 14, 0), yaw=math.radians(160))
    for s, p in ((0, (10.5, 14, 0)), (3.5, (6, 9.5, SITE_Z)), (8.2, (3.6, 6.0, SITE_Z))):
        key(ct, s, loc=p)
    key(ct, 8.9, loc=(2.5, 4.5, SITE_Z + 1.6))  # jump onto the crate
    key(ct, 9.4, loc=(2.5, 4.5, SITE_Z + 0.9))
    key(ct, 21.5, loc=(2.5, 4.5, SITE_Z + 0.9))
    key(ct, 22.2, loc=(-2.0, 2.7, SITE_Z))  # down to the bomb, crouch
    for s, yaw in (
        (0, 160),
        (3.5, 200),
        (4.4, 215),
        (9.0, 200),
        (12.5, 125),
        (17.5, 255),
        (22.2, 190),
    ):
        key(ct, s, rot=(0, 0, math.radians(yaw)))
    crouch = ct.scale.copy()
    key(ct, 22.0, scale=crouch)
    key(ct, 22.4, scale=(1, 1, 0.62))

    t1 = person(
        sc, "T1", red, (-7, -8.5, SITE_Z), yaw=math.radians(-25)
    )  # top of the ramp, clear sightline
    die(t1, 4.6, fall=1.2, side=-1)  # slow motion
    t2 = person(sc, "T2", red, (-10.5, -15, 0), yaw=0.0)  # pushes up the ramp
    key(t2, 8.0, loc=(-10.5, -15, 0))
    key(t2, 9.4, loc=(-7, -9, SITE_Z * 0.8))
    die(t2, 10.2, fall=0.5)
    t3 = person(sc, "T3", red, (11, -10, 2.2), yaw=math.radians(175))  # raised walkway, drops in
    key(t3, 12.5, loc=(11, -10, 2.2))
    key(t3, 12.8, loc=(9.5, -6, 2.6))
    key(t3, 13.2, loc=(8.5, -4, SITE_Z))
    die(t3, 14.6, fall=0.5, side=-1)
    t4 = person(sc, "T4", red, (-9.5, 9, SITE_Z + 1.2), yaw=math.radians(-60))  # corner ledge
    key(t4, 17.0, loc=(-9.5, 9, SITE_Z + 1.2))
    key(t4, 18.2, loc=(-7.8, 7.6, SITE_Z))
    die(t4, 18.6, fall=1.6)  # slow motion

    # weapons: AWP until 8.4 s, then the Deagle (the third-person copies on the CT)
    box("WPN_awp", (0.25, 0.55, 1.35), (0.08, 1.2, 0.12), yellow, ct)
    box("WPN_deagle", (0.25, 0.4, 1.35), (0.06, 0.3, 0.14), yellow, ct)
    flash = mat("FX_tracer", (1.0, 0.85, 0.5), emit=30.0)
    for i, (s, a, b) in enumerate([(4.6, (5.6, 8.7, 2.8), (-7, -8.5, SITE_Z + 1.65)),
                                   (9.6, (2.6, 4.2, 3.3), (-7.3, -10.5, 2.6)),
                                   (10.2, (2.6, 4.2, 3.3), (-7.0, -9.0, 2.6)),
                                   (14.6, (2.4, 4.3, 3.3), (8.5, -4, 2.8)),
                                   (18.5, (2.3, 4.6, 3.3), (-7.8, 7.6, 2.8))]):  # fmt: skip
        a, b = Vector(a), Vector(b)
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=8, radius=0.025, depth=(b - a).length, location=(a + b) / 2
        )
        tr = bpy.context.object
        tr.name = f"FX_tracer{i}"
        tr.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
        tr.data.materials.append(flash)
        show(tr, s, s + 0.12)
    return sc, ct, bomb


def cameras(sc, ct, bomb):
    def cam(name, lens):
        cd = bpy.data.cameras.new(name)
        cd.sensor_fit, cd.sensor_width, cd.lens, cd.clip_start = "HORIZONTAL", 36, lens, 0.05
        c = bpy.data.objects.new(name, cd)
        sc.collection.objects.link(c)
        return c

    def track(c, target):
        k = c.constraints.new("TRACK_TO")
        k.target, k.track_axis, k.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"

    yellow = bpy.data.materials["ID_weapon"]
    blue = bpy.data.materials["ID_ct"]

    def viewmodel(c, kind):
        """The weapon in first person: bottom right of the frame, with a hand."""
        if kind == "awp":
            box("WPN_vm_awp", (0.16, -0.17, -0.55), (0.05, 0.06, 0.75), yellow, c)
        else:
            box("WPN_vm_deagle", (0.17, -0.16, -0.42), (0.04, 0.09, 0.2), yellow, c)
        box("CT_vm_hand", (0.17, -0.2, -0.3), (0.08, 0.07, 0.1), blue, c)

    # S010: free cam, nose on the bomb LED, flies backward across the site and rises
    c = cam("CAM_S010", 24)
    aim = empty(sc, "AIM_S010")
    key(c, 0.0, loc=(-2.2, 3.0, SITE_Z + 0.28))
    key(c, 3.5, loc=(-5, -9, SITE_Z + 3.5))
    key(aim, 0.0, loc=(-2.2, 3.5, SITE_Z + 0.15))
    key(aim, 3.5, loc=(-4, 4, SITE_Z + 1.0))
    track(c, aim)

    # S020: first person, AWP. Scope in, flick left to the long corner, slow-motion headshot
    c = cam("CAM_S020", 24)
    eye = empty(sc, "EYE_ct", (0, 0, 1.65), ct)
    c.parent = eye
    aim = empty(sc, "AIM_S020")
    key(aim, 3.5, loc=(-2, 0, SITE_Z + 1.4))
    key(aim, 4.1, loc=(-3, -6, 1.6))
    key(aim, 4.45, loc=(-7, -8.5, SITE_Z + 1.6))  # the flick
    key(aim, 6.5, loc=(-7, -8.5, SITE_Z + 0.6))
    key(aim, 8.0, loc=(-6, -16, 1.4))
    track(c, aim)
    cd = c.data
    for s, lens in ((3.5, 24), (3.8, 24), (3.9, 85), (5.0, 85), (5.1, 24)):  # scope zoom
        cd.lens = lens
        cd.keyframe_insert("lens", frame=sec(s))
    viewmodel(c, "awp")

    # S030: third person orbit around the CT while he jumps onto the crate and fires twice
    c = cam("CAM_S030", 28)
    aim = empty(sc, "AIM_S030", (0, 0, 1.3), ct)
    for i, s in enumerate((8.0, 9.0, 10.0, 11.0, 12.5)):
        a = math.radians(60 + 55 * i)
        p = Vector((2.5, 4.5, 0)) + Vector((math.cos(a) * 3.6, math.sin(a) * 3.6, SITE_Z + 2.0))
        key(c, s, loc=p)
    track(c, aim)

    # S040: first person on the crate, Deagle: the walkway drop, the flash, the blind kill
    c = cam("CAM_S040", 26)
    c.parent = eye
    aim = empty(sc, "AIM_S040")
    key(aim, 12.5, loc=(10, -8, 3.0))
    key(aim, 13.2, loc=(8.5, -4, 2.6))
    key(aim, 14.6, loc=(8.5, -4, 2.4))
    key(aim, 17.0, loc=(7, -3, 1.8))
    track(c, aim)
    viewmodel(c, "deagle")
    wm = mat("FX_flash", (1.0, 1.0, 1.0), emit=0.0)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, -0.2))
    fl = bpy.context.object
    fl.name, fl.parent = "FX_flash_screen", c
    fl.data.materials.append(wm)
    show(fl, 13.4, 14.5)  # the screen goes white, then fades
    s_emit = next(n for n in wm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs[
        "Emission Strength"
    ]
    for s, v in ((13.4, 60.0), (13.9, 30.0), (14.5, 0.0)):
        s_emit.default_value = v
        s_emit.keyframe_insert("default_value", frame=sec(s))

    # S050: overhead, slow spiral down over the corner: the wallbang, the slow-motion fall
    c = cam("CAM_S050", 28)
    aim = empty(sc, "AIM_S050", (-6.5, 7.4, SITE_Z + 0.8))
    for i, s in enumerate((17.0, 18.5, 20.0, 22.0)):
        a = math.radians(-90 + 70 * i)
        r, h = 9 - i * 1.6, 16 - i * 3.5
        key(c, s, loc=(-5 + math.cos(a) * r, 6 + math.sin(a) * r, SITE_Z + h))
    track(c, aim)

    # S060: first person crouched over the bomb, the kit, the last 0.9 s
    c = cam("CAM_S060", 28)
    aim = empty(sc, "AIM_S060", (-2.2, 3.6, SITE_Z + 0.1))
    key(c, 22.0, loc=(-1.0, 1.6, SITE_Z + 1.5))  # crouched over it, slow push in, slight drift
    key(c, 25.0, loc=(-1.5, 2.3, SITE_Z + 1.05))
    key(c, 28.0, loc=(-1.8, 2.75, SITE_Z + 0.8))
    for s, lens in ((22.0, 28), (28.0, 42)):
        c.data.lens = lens
        c.data.keyframe_insert("lens", frame=sec(s))
    track(c, aim)
    kit = box("CT_vm_kit", (0.06, -0.2, -0.6), (0.14, 0.08, 0.05), blue, c)
    hand = box("CT_vm_hand_l", (-0.12, -0.22, -0.55), (0.08, 0.07, 0.1), blue, c)
    for o in (kit, hand):  # the hands reach in toward the bomb
        key(o, 22.2, loc=o.location + Vector((0, -0.08, 0.1)))
        key(o, 24.0, loc=o.location + Vector((0, -0.08, -0.1)))

    # S070: rise straight up from the defused bomb to an aerial of the town
    c = cam("CAM_S070", 24)
    aim = empty(sc, "AIM_S070")
    key(c, 28.0, loc=(-2.6, 2.0, SITE_Z + 1.6))
    key(c, 30.0, loc=(-14, -30, 55))
    key(aim, 28.0, loc=(-2.2, 3.6, SITE_Z))
    key(aim, 30.0, loc=(-4, 0, 0))
    track(c, aim)

    # first person: hide the CT's own body; each viewmodel only in its own shot
    for o in sc.objects:
        if o.name.startswith(("CT_legs", "CT_torso", "CT_head", "CT_arms")):
            visible(o, THIRD)
    visible(bpy.data.objects["WPN_awp"], [(0.0, 3.5), (8.0, 8.4)])
    visible(bpy.data.objects["WPN_deagle"], [(8.4, 12.5), (17.0, 22.0), (28.0, 31.0)])
    for o in bpy.data.objects["CAM_S020"].children:
        visible(o, [POV[0]])
    for o in bpy.data.objects["CAM_S040"].children:
        if o.name != "FX_flash_screen":
            visible(o, [POV[1]])
    for o in bpy.data.objects["CAM_S060"].children:
        visible(o, [POV[2]])

    for shot, s in SHOTS:
        m = sc.timeline_markers.new(shot, frame=sec(s))
        m.camera = bpy.data.objects[f"CAM_{shot}"]
    sc.camera = bpy.data.objects["CAM_S010"]


def main():
    out = sys.argv[sys.argv.index("--out") + 1]
    sc, ct, bomb = build()
    cameras(sc, ct, bomb)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
    print(f"built {out}: {len(sc.objects)} objects, frames 1-{END}")


main()
