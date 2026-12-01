"""FLOODLINE: a strike team takes a dam in a night storm and blows the spillway gates.

Blockout for Seedance 2.5 reference-to-video: camera, staging and timing, not the look.

blender -b --factory-startup -P examples/blockouts/floodline.py -- --out floodline.blend

Check:
blender -b floodline.blend -P camcheck.py -- --subject LEAD,HOST,GUN,HELI,SPILL \n    --ignore LEAD,RIFLE,FX,SPILL_jet --clearance 0.25

30 s, 21:9, 24 fps, 1680x720. Ten shots cut on timeline markers, one camera each.
Colour ID: @Lead blue, @Hostiles red, @Gunship magenta, rifles yellow; the dam in concrete grey.
Object prefixes: LEAD, HOST, GUN, HELI (transport helicopters), RIFLE, FX, DAM, HALL, SPILL.
Nobody handles a small object: every rifle is in the hands from the first frame.
"""

import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "../../.claude/skills/blender-cinema/scripts"
    ),
)
import blockkit as bk  # noqa: E402
import camrig as cr  # noqa: E402
from camrig import Beat  # noqa: E402

FPS, SECONDS = 24, 30
SHOTS = [0.0, 3.0, 5.5, 8.5, 11.0, 13.5, 16.5, 19.5, 23.0, 27.5]
END_OF = dict(zip(SHOTS, SHOTS[1:] + [30.0], strict=True))
HALL = Vector((0, -600, -80))  # the turbine hall set, away from the dam
VOID = Vector((4000, 0, 0))  # the last shot: a black void, one muzzle flash


def frame(s):
    return int(round(s * FPS)) + 1


def spin(ob, rps, t0=0.0, t1=SECONDS):
    for s, a in ((t0, 0.0), (t1, rps * (t1 - t0) * 2 * math.pi)):
        ob.rotation_euler.z = a
        ob.keyframe_insert("rotation_euler", index=2, frame=frame(s))


def flash(light, times, peak):
    """Energy spikes at the given seconds, two frames long."""
    keys = [(1, 0.0)]
    for s in times:
        keys += [(frame(s) - 1, 0.0), (frame(s), peak), (frame(s) + 2, 0.0)]
    for f, v in sorted(keys):
        light.energy = v
        light.keyframe_insert("energy", frame=f)


def tracer(name, a, b, s, material, dur=0.12):
    a, b = Vector(a), Vector(b)
    t = bk.cyl(name, (a + b) / 2, 0.03, (b - a).length, material, verts=6)
    t.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    bk.visible(t, [(s, s + dur)])
    return t


def heli(sc, name, body_mat, rotor_mat, loc, scale=1.0):
    root = bk.empty(sc, name, loc)
    k = scale
    # hollow cabin, the +X side open (the door): floor, roof, port wall, nose, rear
    for part, loc, size in (("floor", (0, 0, -1.45), (3.2, 9, 0.1)), ("roof", (0, 0, 1.45), (3.2, 9, 0.1)),
                            ("port", (-1.55, 0, 0), (0.1, 9, 3.0)), ("nose", (0, -4.45, 0), (3.2, 0.1, 3.0)),
                            ("rear", (0, 4.45, 0), (3.2, 0.1, 3.0))):  # fmt: skip
        bk.box(
            f"{name}_{part}", tuple(v * k for v in loc), tuple(v * k for v in size), body_mat, root
        )
    bk.box(f"{name}_tail", (0, 9 * k, 0.6 * k), (0.8 * k, 10 * k, 0.9 * k), body_mat, root)
    bk.box(f"{name}_fin", (0, 13.5 * k, 2.0 * k), (0.3 * k, 1.6 * k, 2.6 * k), body_mat, root)
    r = bk.cyl(f"{name}_rotor", (0, 0, 2.0 * k), 7.5 * k, 0.08, rotor_mat, root, verts=32)
    spin(r, 4.0)
    return root


def build():
    sc = bk.scene(SECONDS, FPS, (1680, 720))
    # storm night, readable: the prompt carries the mood. Lightning flashes in the sky colour.
    night, bolt = (0.035, 0.045, 0.07), (0.55, 0.6, 0.75)
    sky = [(0.0, night)]
    for s in (0.6, 11.6, 24.0):
        sky += [(s - 1 / FPS, night), (s, bolt), (s + 2 / FPS, night)]
    sky += [(27.5 - 1 / FPS, night), (27.5, (0, 0, 0))]
    bk.sky(sc, sorted(sky))
    moon = bk.sun(sc, direction=(0.4, 0.6, -0.7), energy=1.2, color=(0.7, 0.8, 1.0), softness=20)
    for s, e in ((0.0, 1.2), (27.5 - 1 / FPS, 1.2), (27.5, 0.0)):
        moon.data.energy = e
        moon.data.keyframe_insert("energy", frame=frame(s))

    concrete = bk.mat("DAM_concrete", (0.42, 0.42, 0.40), rough=0.9)
    dark = bk.mat("DAM_shadow", (0.24, 0.24, 0.24), rough=0.9)
    rock = bk.mat("DAM_rock", (0.18, 0.17, 0.15), rough=1.0)
    water = bk.mat("DAM_water", (0.05, 0.08, 0.10), rough=0.15)
    steel = bk.mat("DAM_steel", (0.30, 0.31, 0.33), rough=0.5, metal=0.6)
    lamp = bk.mat("FX_lamp", (1.0, 0.85, 0.6), emit=25.0)
    blue = bk.mat("ID_lead", (0.12, 0.30, 0.85))
    red = bk.mat("ID_hostile", (0.85, 0.12, 0.10))
    magenta = bk.mat("ID_gunship", (0.80, 0.15, 0.75))
    yellow = bk.mat("ID_rifle", (0.95, 0.80, 0.10))
    heli_mat = bk.mat("HELI_olive", (0.20, 0.23, 0.18), rough=0.6)
    rotor = bk.mat("HELI_rotor", (0.08, 0.08, 0.08), rough=0.4)
    fire = bk.mat("FX_tracer", (1.0, 0.75, 0.35), emit=40.0)

    # the dam: crest along X at z = 0, reservoir north (+Y) at -4, river 90 m down to the south
    bk.box("DAM_crest", (0, 0, -1), (240, 12, 2), concrete)
    bk.box("DAM_body", (0, -22, -46), (240, 44, 88), concrete, rot=(math.radians(-18), 0, 0))
    bk.box("DAM_parapet_n", (0, 6.2, 0.55), (240, 0.4, 1.1), dark)
    bk.box("DAM_parapet_s", (0, -6.2, 0.55), (240, 0.4, 1.1), dark)
    bk.box("DAM_reservoir", (0, 400, -4), (1200, 788, 0.2), water)
    bk.box("DAM_river", (0, -500, -90), (300, 800, 0.2), water)
    for side in (-1, 1):  # canyon walls
        bk.box(f"DAM_canyon{side}", (side * 190, -150, -30), (140, 1400, 140), rock)
    bk.box("DAM_barrier", (21, -1.5, 0.5), (0.8, 4.0, 1.0), concrete)  # Lead's cover
    # floodlight towers on the downstream edge; the one at x = 40 blows at 12.3 s
    for x in (-60, 0, 40, 90):
        parts = bk.lattice_tower(f"DAM_tower{x}", (x, -9), 0.8, 18, steel, step=4.5, beam=0.15)
        head = bk.box(f"FX_lamp{x}", (x, -9, 18.5), (2.4, 0.6, 1.2), lamp)
        bpy.ops.object.light_add(type="SPOT", location=(x, -9.5, 18))
        spot = bpy.context.object
        spot.name, spot.data.energy, spot.data.spot_size = f"FX_spot{x}", 7000, math.radians(60)
        spot.rotation_euler = (math.radians(35), 0, 0)
        if x == 40:  # topples and goes dark
            for o in parts + [head]:
                bk.visible(o, [(0, 12.3)])
            spot.data.keyframe_insert("energy", frame=frame(12.2))
            spot.data.energy = 0
            spot.data.keyframe_insert("energy", frame=frame(12.3))
            bk.billow("FX_towerburst", (40, -9, 14), 12.3, count=10, reach=(2, 6), size=(3, 5),
                      late=(6, 9), seed=3)  # fmt: skip
    # the gantry crane, hostiles on its beam 40 m from the cover
    for y in (-5, 5):
        bk.box(f"DAM_crane_leg{y}", (60, y, 11), (1.2, 1.2, 22), steel)
    bk.box("DAM_crane_beam", (60, 0, 22.6), (2.0, 14, 1.4), steel)
    # the control room on the crest, west; it blows at 17.0 s
    bk.box("DAM_control", (-40, 3.6, 4), (16, 5, 8), concrete)
    glass = bk.mat("FX_window", (0.9, 0.95, 1.0), emit=6.0)
    win = bk.box("FX_control_windows", (-40, 1.05, 5), (14, 0.1, 2.4), glass)
    bk.visible(win, [(0, 17.0)])
    boom = bk.mat("FX_fireball", (1.0, 0.45, 0.1), emit=30.0)
    for i in range(10):
        b = bk.sphere(f"FX_boom{i}", (-40 + (i - 4.5) * 1.4, 0.5, 5), 1.0, boom)
        bk.key(b, 0, scale=(0.01,) * 3)
        bk.key(b, 17.0, scale=(0.01,) * 3)
        bk.key(b, 19.5, loc=(-40 + (i - 4.5) * 2.0, -0.5 - i % 3, 4 + i % 4), scale=(2.6,) * 3)
    # the six spillway gates on the downstream face; charges blow them at 23.6 s
    gate = bk.mat("SPILL_gate", (0.30, 0.28, 0.26), metal=0.5)
    foam = bk.mat("SPILL_water", (0.92, 0.95, 0.97), rough=0.3, emit=1.5)
    for i in range(6):
        x = -50 + i * 20
        g = bk.box(f"SPILL_gate{i}", (x, -10, -14), (12, 1.0, 10), gate)
        bk.visible(g, [(0, 23.6)])
        jet = bk.box(f"SPILL_jet{i}", (x, -12, -14), (14, 1, 9), foam)
        bk.pivot_mesh(jet, (0, -0.5, 0))
        bk.key(jet, 0, scale=(14, 0.01, 9), rot=(math.radians(30), 0, 0))
        bk.key(jet, 23.6, scale=(14, 0.01, 9))
        bk.key(jet, 26.5, scale=(17, 120, 13))
    bk.billow("FX_spray", (0, -120, -85), 24.6, count=14, reach=(30, 80), size=(10, 16),
              late=(18, 26), seed=5)  # fmt: skip

    # the turbine hall: a 60 m corridor, turbines on the left, red emergency light
    hall_red = bk.mat("HALL_red", (1.0, 0.08, 0.05), emit=8.0)
    bk.box("HALL_floor", HALL + Vector((30, 0, -0.1)), (80, 14, 0.2), dark)
    bk.box("HALL_roof", HALL + Vector((30, 0, 12)), (80, 14, 0.4), dark)
    bk.box("HALL_wall_r", HALL + Vector((30, -6, 6)), (80, 0.4, 12), concrete)
    bk.box("HALL_wall_l", HALL + Vector((30, 7, 6)), (80, 0.4, 12), concrete)
    for i in range(6):
        bk.cyl(f"HALL_turbine{i}", HALL + Vector((i * 12, 3.2, 1.5)), 2.6, 3.0, steel, verts=32)
        bk.box(f"HALL_strip{i}", HALL + Vector((i * 12 + 6, -5.7, 10)), (5, 0.2, 0.3), hall_red)
    bpy.ops.object.light_add(type="AREA", location=HALL + Vector((30, 0, 11)))
    hl = bpy.context.object
    hl.name, hl.data.energy, hl.data.size, hl.data.color = "HALL_light", 5000, 40, (1, 0.2, 0.15)

    # cast
    lead = bk.person(sc, "LEAD", blue, (0, 0, 0))
    bk.box("RIFLE_lead", (0.22, 0.45, 1.3), (0.08, 0.95, 0.12), yellow, lead)
    heli1 = heli(sc, "HELI1", heli_mat, rotor, (15, 320, 35))
    heli2 = heli(sc, "HELI2", heli_mat, rotor, (-25, 350, 42))
    h1 = cr.path(
        [(0, (15, 320, 35)), (5.5, (15, 40, 22)), (13.5, (0, 60, 28)), (30, (-20, 80, 30))]
    )
    h2 = cr.path([(0, (-25, 350, 42)), (5.5, (-30, 70, 26)), (30, (-60, 120, 34))])
    bk.drive(heli1, h1)
    bk.drive(heli2, h2)
    # Lead: seated at the helicopter door (cabin interior on HELI1), then the crest
    seat = lambda t: tuple(Vector(h1(t)) + Vector((0.9, 1.2, -1.4)))  # noqa: E731
    crest = cr.path([(5.5, (0, -2, 0)), (8.0, (17.5, -2, 0)), (8.5, (19.6, -1.6, 0))])
    side = cr.path(
        [(16.5, (-46, -2.6, 0)), (17.1, (-42, -2.6, 0)), (19.5, (-38.5, -3.2, 0))]
    )  # slow motion
    edge = (-10, -5.2, 0)

    def lead_at(t):
        if t < 5.5:
            return seat(t)
        if t < 16.5:
            return crest(t)
        if t < 19.5:
            return side(t)
        return edge

    bk.drive(lead, lead_at, 0, 27.4)
    for s, yaw in (
        (0, 90),
        (3.0, 90),
        (4.4, 160),
        (5.5, -90),
        (8.5, -90),
        (16.5, -90),
        (19.5, 180),
    ):
        bk.key(lead, s, rot=(0, 0, math.radians(yaw)))
    bk.key(lead, 0, scale=(1, 1, 0.62))  # seated
    bk.key(lead, 5.4, scale=(1, 1, 0.62))
    bk.key(lead, 5.5, scale=(1, 1, 1))
    bk.key(lead, 8.0, scale=(1, 1, 1))
    bk.key(lead, 8.5, scale=(1, 1, 0.62))  # slide into cover, crouched
    bk.key(lead, 9.0, scale=(1, 1, 0.8))  # rises over the barrier
    bk.key(lead, 16.4, scale=(1, 1, 0.8))
    bk.key(lead, 16.5, scale=(1, 1, 1))
    bk.key(lead, 17.6, rot=(0, 0, math.radians(-90)))  # the dive, slow motion
    bk.key(lead, 19.3, rot=(math.radians(-70), 0, math.radians(-90)))
    bk.key(lead, 19.5, rot=(0, 0, math.radians(180)))
    lead_close = bk.person(sc, "LEAD_close", blue, VOID, yaw=math.radians(90))
    bk.box("RIFLE_close", (0.22, 0.45, 1.3), (0.08, 0.95, 0.12), yellow, lead_close)

    hosts = []
    for i, p in enumerate([(60, -3, 23.3), (60, 3.5, 23.3), (63, -5.5, 0), (66, 4, 0)]):
        h = bk.person(sc, f"HOST{i}", red, p, yaw=math.radians(90))
        bk.box(f"RIFLE_host{i}", (0.22, 0.45, 1.3), (0.08, 0.95, 0.12), yellow, h)
        hosts.append(h)
    bk.fall(hosts[0], 10.4, duration=0.5, side=-1)
    bk.fall(hosts[2], 12.9, duration=0.5)
    # the hall hostile steps out from the last turbine and drops behind it
    h4 = bk.person(sc, "HOST_hall", red, HALL + Vector((48, 3.2, 0)), yaw=math.radians(-90))
    bk.box("RIFLE_hall", (0.22, 0.45, 1.3), (0.08, 0.95, 0.12), yellow, h4)
    bk.key(h4, 14.6, loc=HALL + Vector((48, 3.2, 0)))
    bk.key(h4, 15.0, loc=HALL + Vector((47, 0.2, 0)))
    bk.key(h4, 15.7, loc=HALL + Vector((47, 0.2, 0)))
    bk.key(h4, 16.0, loc=HALL + Vector((48, 1.6, 0)))
    bk.fall(h4, 15.8, duration=0.4)

    # tracers: the crest firefight and the hall
    shots = [
        (9.3, (20.0, -1.6, 1.4), (60, -3, 24.4)),
        (9.7, (20.0, -1.6, 1.4), (60, 3.5, 24.4)),
        (10.3, (20.0, -1.6, 1.4), (60, -3, 24.6)),
        (6.4, (60, 3.5, 24.4), (10, -2, 0.2)),  # incoming, chips the crest ahead of her
        (7.1, (63, -5.5, 1.4), (14, -2.4, 0.2)),
        (7.8, (60, -3, 24.4), (17, -1.0, 0.2)),
        (11.4, (20.0, -1.6, 1.4), (63, -5.5, 1.5)),
        (11.8, (60, 3.5, 24.4), (21, -1.0, 1.0)),
        (12.4, (20.0, -1.6, 1.4), (63, -5.5, 1.5)),
        (12.9, (66, 4, 1.4), (21, -2.4, 1.0)),
        (13.2, (20.0, -1.6, 1.4), (66, 4, 1.5)),
    ]
    for i, (s, a, b) in enumerate(shots):
        tracer(f"FX_tracer{i:02d}", a, b, s, fire)
    for i, s in enumerate((15.3, 15.45, 15.6)):
        tracer(f"FX_hall{i}", HALL + Vector((36, 0, 1.4)), HALL + Vector((47, 0.2, 1.4)), s, fire)

    # the gunship rises from below the dam face, its spotlight finds Lead
    gun = heli(sc, "GUN", magenta, rotor, (0, -60, -70), scale=1.3)
    g = cr.path([(19.5, (0, -60, -70)), (22.0, (-6, -32, 10)), (23.6, (-8, -30, 12)),
             (27.5, (-90, -80, 34))])  # fmt: skip
    bk.drive(gun, g, 19.0, 27.5)
    for o in gun.children:
        bk.visible(o, [(19.5, 27.5)])
    bpy.ops.object.light_add(type="SPOT", location=(0, -6, -1))
    gs = bpy.context.object
    gs.name, gs.data.energy, gs.data.spot_size = "FX_gunspot", 0, math.radians(12)
    gs.parent = gun
    k = gs.constraints.new("TRACK_TO")
    k.target, k.track_axis, k.up_axis = lead, "TRACK_NEGATIVE_Z", "UP_Y"
    for s, e in ((19.4, 0), (19.5, 900000), (27.4, 900000), (27.5, 0)):
        gs.data.energy = e
        gs.data.keyframe_insert("energy", frame=frame(s))

    # the last shot: a black void, one muzzle flash lights the visor at 28.6 s
    bpy.ops.object.light_add(type="POINT", location=VOID + Vector((0.6, 1.2, 1.4)))
    mf = bpy.context.object
    mf.name, mf.data.color = "FX_muzzle", (1, 0.75, 0.4)
    flash(mf.data, [28.6], 3000)
    return sc, lead, lead_close, heli1, gun, h1, g, lead_at


def cameras(sc, lead, lead_close, heli1, gun, h1, g, lead_at):
    def cam(name, lens):
        cd = bpy.data.cameras.new(name)
        cd.sensor_fit, cd.sensor_width, cd.lens, cd.clip_start = "HORIZONTAL", 36, lens, 0.05
        c = bpy.data.objects.new(name, cd)
        sc.collection.objects.link(c)
        return c

    def shot(i, beats):
        s = SHOTS[i]
        c = cam(f"CAM_S{(i + 1) * 10:03d}", beats[0].lens)
        cr.bake(c, beats, FPS, start=frame(s), end=frame(END_OF[s]) - 1)
        return c

    lead_fn = lambda t: lead_at(t)  # noqa: E731
    out = []
    # S010 drone low over the water behind the helicopters, pushing toward the dam
    out.append(shot(0, [Beat(0.0, (h1, (-8, 26, 4)), (h1, (0, -40, -4)), 30),
                        Beat(3.0, (h1, (-6, 20, 2)), (None, (0, 0, 0)), 30)]))  # fmt: skip
    # S020 inside the cabin, looking past Lead out of the open door toward the dam
    out.append(shot(1, [Beat(3.0, (h1, (-0.9, 3.2, -0.1)), (h1, (6, -16, -4)), 22),
                        Beat(5.5, (h1, (-0.8, 2.9, -0.1)), (h1, (6, -20, -5)), 22)]))  # fmt: skip
    # S030 low third person tracking behind her run, she slides behind the barrier
    out.append(shot(2, [Beat(5.5, (lead_fn, (-5, 1.6, 0.7)), (lead_fn, (6, -0.5, 0.9)), 30),
                        Beat(8.5, (lead_fn, (-3.6, 1.4, 0.6)), (lead_fn, (6, -0.3, 0.7)), 30)]))  # fmt: skip
    # S040 bodycam on her chest: over the barrier at the crane
    out.append(shot(3, [Beat(8.5, (lead_fn, (0.35, 0, 1.05)), (None, (60, 0, 20)), 24),
                        Beat(11.0, (lead_fn, (0.35, 0, 1.15)), (None, (60, 0, 23)), 24)]))  # fmt: skip
    # S050 drone high over the crest, slow orbit, tracers both ways, the tower blows
    out.append(shot(4, [Beat(11.0, (None, (0, -55, 45)), (None, (40, 0, 2)), 28),
                        Beat(13.5, (None, (35, -62, 42)), (None, (40, 0, 4)), 28)]))  # fmt: skip
    # S060 first person sprint down the turbine hall
    run = cr.path([(13.5, HALL + Vector((14, 0, 1.6))), (15.2, HALL + Vector((34, 0, 1.6))),
               (16.5, HALL + Vector((38, 0, 1.6)))])  # fmt: skip
    out.append(shot(5, [Beat(13.5, (run, (0, 0, 0)), (run, (20, 0, -0.1)), 20),
                        Beat(15.3, (run, (0, 0, 0)), (None, tuple(HALL + Vector((47, 0.4, 1.3)))), 22),
                        Beat(16.5, (run, (0, 0, 0)), (None, tuple(HALL + Vector((48, 1.0, 0.5)))), 22)]))  # fmt: skip
    # S070 side-on slow motion: the control room blows behind her as she dives at the camera
    out.append(shot(6, [Beat(16.5, (lead_fn, (1.5, -2.3, 1.1)), (lead_fn, (-0.5, 3, 1.4)), 22),
                        Beat(19.5, (lead_fn, (0.8, -2.2, 0.8)), (lead_fn, (-0.5, 3, 1.0)), 22)]))  # fmt: skip
    # S080 drone facing the dam wall: the gunship rises, its light finds her on the crest
    out.append(shot(7, [Beat(19.5, (None, (25, -95, -50)), (g, (0, 0, 0)), 30),
                        Beat(23.0, (None, (18, -80, -18)), (g, (0, 0, -2)), 30)]))  # fmt: skip
    # S090 drone pulls back fast and high: the gates blow, the walls of water, the gunship veers off
    out.append(shot(8, [Beat(23.0, (None, (60, -90, -10)), (None, (-10, -20, -10)), 28),
                        Beat(27.5, (None, (105, -320, 45)), (None, (-10, -60, -40)), 26)]))  # fmt: skip
    # S100 black: her helmet in profile, one flash
    vc = lambda t: tuple(VOID)  # noqa: E731
    out.append(shot(9, [Beat(27.5, (vc, (1.6, 0.4, 1.6)), (vc, (0, 0.15, 1.6)), 50),
                        Beat(30.0, (vc, (1.4, 0.4, 1.6)), (vc, (0, 0.15, 1.6)), 55)]))  # fmt: skip

    # bodycam: her own body hidden, the rifle and a hand in the bottom of the frame
    bodycam = [(8.5, 11.0)]
    third = [(0.0, 8.5), (11.0, 30.0)]
    for o in lead.children:
        bk.visible(o, third)
    c4 = out[3]
    yellow, blue = bpy.data.materials["ID_rifle"], bpy.data.materials["ID_lead"]
    for o in (bk.box("RIFLE_vm", (0.10, -0.16, -0.55), (0.05, 0.06, 0.8), yellow, c4),
              bk.box("LEAD_vm_hand", (0.12, -0.2, -0.32), (0.09, 0.08, 0.1), blue, c4)):  # fmt: skip
        bk.visible(o, bodycam)
    c6 = out[5]
    for o in (bk.box("RIFLE_vm_hall", (0.10, -0.16, -0.55), (0.05, 0.06, 0.8), yellow, c6),
              bk.box("LEAD_vm_hall", (0.12, -0.2, -0.32), (0.09, 0.08, 0.1), blue, c6)):  # fmt: skip
        bk.visible(o, [(13.5, 16.5)])
    for o in lead_close.children:
        bk.visible(o, [(27.5, 30.0)])
    cr.cuts(sc, list(zip(SHOTS, out, strict=True)), FPS)


def main():
    out = sys.argv[sys.argv.index("--out") + 1]
    args = build()
    cameras(*args)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
    print(f"built {out}: {len(bpy.context.scene.objects)} objects")


main()
