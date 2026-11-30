"""CALVING — a kayaker, a 70 m glacier wall, a collapsing ice tower and the wave she surfs.

blender -b --factory-startup -P examples/blockouts/calving.py -- --out calving.blend

15 s, 16:9, 24 fps, one continuous camera move. Built with blockkit (geometry) and camrig
(camera beats anchored to the kayak). Subject prefix for camcheck: PADDLER.
"""

import math
import os
import sys

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "../../.claude/skills/blender-cinema/scripts"
    ),
)
import blockkit as bk  # noqa: E402
import bpy  # noqa: E402
import camrig  # noqa: E402
from camrig import Beat  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

SECONDS, WALL_Y, TOWER_X = 15.0, 60.0, 18.0


def kayak(t):
    """Straight run at the wall for 12 s, then the wave lifts and turns the kayak."""
    if t <= 12.0:
        return Vector((0.0, -70 + 48 * t / 12.0, 0.0))
    u = (t - 12.0) / 3.0
    lift = math.sin(min(u / 0.75, 1.0) * math.pi) * 2.4
    return Vector((14 * u * u, -22 - 8 * u, lift))


def kayak_yaw(t):
    return 0.0 if t <= 12.0 else math.radians(-70) * min((t - 12.0) / 1.2, 1.0)


def head(t):
    return kayak(t) + Vector((0, 0.3, 0.85))


def build():
    sc = bk.scene(SECONDS)
    bk.sky(sc, [(0, (0.42, 0.46, 0.52))])
    bk.sun(sc, direction=(-0.5, 0.4, -0.75), energy=2.2, softness=30)
    bk.mist("MIST", (0, -10, 40), (400, 300, 80))
    ice = bk.mat("glacier_ice", (0.22, 0.42, 0.60), rough=0.45)
    bk.ground("LAKE", 3000, bk.mat("lake", (0.06, 0.10, 0.11), rough=0.08))
    import random

    rnd = random.Random(7)
    x = -260.0
    while x < 260:  # jagged glacier face, with a gap for the tower
        w, h = rnd.uniform(6, 14), rnd.uniform(58, 76)
        if abs(x + w / 2 - TOWER_X) >= 7:
            bk.box(
                f"GLACIER_{int(x)}",
                (x + w / 2, WALL_Y + rnd.uniform(0, 6) + 20, h / 2),
                (w, 40, h),
                ice,
            )
        x += w
    bk.box(
        "GLACIER_back", (0, WALL_Y + 160, 40), (900, 240, 80), bk.mat("snow", (0.82, 0.85, 0.88))
    )
    rock = bk.mat("rock", (0.22, 0.21, 0.20), rough=0.9)
    for i, (mx, my, mh) in enumerate(
        [(-260, 420, 260), (-60, 520, 340), (180, 460, 300), (380, 400, 220)]
    ):
        bk.cone(f"MOUNTAIN{i}", (mx, my, mh / 2), mh * 0.9, 0, mh, rock, verts=7)

    # kayak (red), paddle (black), kayaker (grey proxy)
    grey, black = bk.mat("proxy_grey", (0.45, 0.45, 0.45)), bk.mat("paddle", (0.02, 0.02, 0.02))
    root = bk.empty(sc, "KAYAK")
    hull = bk.sphere(
        "KAYAK_hull", (0, 0, 0.12), 1.0, bk.mat("kayak_red", (0.55, 0.03, 0.03), rough=0.3), root
    )
    hull.scale = (0.32, 2.6, 0.2)
    paddle = bk.empty(sc, "KAYAK_paddle_root", (0, 0.15, 0.75), root)
    bk.box("KAYAK_paddle_shaft", (0, 0, 0), (2.2, 0.04, 0.04), black, paddle)
    for s in (-1, 1):
        bk.box(f"KAYAK_paddle_blade{s}", (s * 1.1, 0, 0), (0.25, 0.03, 0.45), black, paddle)
    pad = bk.empty(sc, "PADDLER", parent=root)
    bk.cyl("PADDLER_torso", (0, 0.1, 0.55), 0.2, 0.62, grey, pad)
    bk.sphere("PADDLER_head", (0, 0.1, 1.0), 0.13, grey, pad)
    for s in (-1, 1):
        bk.box(f"PADDLER_arm{s}", (s * 0.3, 0.25, 0.7), (0.09, 0.42, 0.09), grey, pad,
               rot=(math.radians(-35), 0, s * math.radians(20)))  # fmt: skip
    t = 0.0
    while t <= SECONDS:  # paddle strokes and the kayak's path
        bk.key(paddle, t, rot=(0, math.radians(35 if int(t * 2) % 2 else -35), 0))
        t += 0.5
    t = 0.0
    while t <= SECONDS:
        bk.key(root, t, loc=kayak(t), rot=(0, 0, kayak_yaw(t)))
        t += 0.25

    # the ice tower topples left into the lake; origin at its front bottom edge
    tower = bk.box(
        "TOWER", (0, 0, 0), (1, 1, 1), bk.mat("fresh_ice", (0.62, 0.80, 0.92), rough=0.3)
    )
    tower.scale = (1, 1, 1)
    tower.data.transform(Matrix.Diagonal((11, 9, 48, 1)) @ Matrix.Translation((0, 0.5, 0.5)))
    r = lambda a, b: (math.radians(a), math.radians(b), 0)  # noqa: E731
    for s, p, rot in ((0, (0, -2, 0), r(0, 0)), (8.4, (0, -2, 0), r(0, 0)), (9.0, (0, -2.5, -0.5), r(-4, -4)),
                      (10.2, (-2, -4, -2), r(-22, -35)), (10.9, (-5, -7, -5), r(-35, -75)),
                      (12.0, (-8, -12, -14), r(-40, -90))):  # fmt: skip
        bk.key(tower, s, loc=(TOWER_X + p[0], WALL_Y + p[1], p[2]), rot=rot)

    wave = bk.cyl(
        "WAVE",
        (0, 0, 0),
        1,
        1,
        bk.mat("wave", (0.45, 0.58, 0.6), rough=0.2),
        verts=32,
        rot=(0, math.radians(90), 0),
    )
    for s, p, sz in ((0, (TOWER_X - 4, WALL_Y - 12, -6), (0.01,) * 3), (10.8, (TOWER_X - 4, WALL_Y - 12, -6), (0.01,) * 3),
                     (11.4, (TOWER_X - 4, WALL_Y - 18, -1), (3, 3, 90)), (13.0, (6, -24, -0.1), (2.2, 5, 140)),
                     (15.0, (2, -50, -1.5), (1.2, 6, 160))):  # fmt: skip
        bk.key(wave, s, loc=p, scale=sz)

    floe = bk.mat("floe", (0.80, 0.86, 0.90), rough=0.5)
    bk.scatter(
        "FLOE",
        40,
        ((-110, 110), (-110, 50)),
        (1.5, 7),
        floe,
        keep_clear=[(0, -60, 12), (0, -30, 12), (-30, -52, 18)],
    )
    for i, (fx, fy) in enumerate([(-15, -66), (16, -58), (-16, -40)]):  # close passes: parallax
        bk.box(f"FLOE_near{i}", (fx, fy, 0.5), (4, 7, 2.2), floe)
    return sc


def camera(sc):
    cd = bpy.data.cameras.new("CAM")
    cd.sensor_fit, cd.sensor_width, cd.clip_end = "HORIZONTAL", 36, 5000
    cam = bpy.data.objects.new("CAM", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    beats = [
        Beat(0.0, (kayak, (8, -45, 38)), (kayak, (0, 14, 0)), 24),  # high above, behind the kayak
        Beat(3.0, (kayak, (-2.5, -9, 1.0)), (head, (0, 0, 0)), 24),  # dived to the water
        Beat(6.0, (kayak, (-5.0, 0.5, 1.2)), (head, (0, 0, 0)), 28),  # side tracking
        Beat(
            9.0, (kayak, (-1.2, -5.5, 0.5)), (None, (4, WALL_Y, 30)), 22
        ),  # low, looking up the wall
        Beat(12.0, (kayak, (-28, -36, 14)), (None, (6, 4, 7)), 26),  # collapse and kayak together
        Beat(13.0, (kayak, (-8, -6, 2.0)), (head, (0, 0, 0)), 28),  # water level on the swell
        Beat(15.0, (kayak, (-18, -55, 40)), (None, (4, 10, 4)), 24),  # wide aerial
    ]
    camrig.bake(cam, beats, fps=24)


def main():
    out = sys.argv[sys.argv.index("--out") + 1]
    sc = build()
    camera(sc)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
    print(f"built {out}: {len(sc.objects)} objects, frames 1-{sc.frame_end}")


main()
