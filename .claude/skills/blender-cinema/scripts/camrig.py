"""Camera rig for blockouts: camera beats anchored to moving subjects, baked to keyframes.

A beat is where the camera is and what it looks at, at one second, each relative to an anchor:

    Beat(3.0, cam=(kayak, (-2.5, -9, 1.0)), aim=(head, (0, 0, 0)), lens=24)

An anchor is a function of time returning a point (the kayak's position, the rocket's base), or
None for the world origin. Between two beats:
  - the camera offset is eased (smoothstep) and added to the anchor *at the current time*, so the
    camera never lags behind a moving subject between beats;
  - the view direction turns evenly (slerp) from the old target to the new one, whatever their
    distances, so a target that jumps from 4 m to 100 m away does not whip the camera;
  - the lens is eased too.

    import camrig
    camrig.bake(camera_obj, beats, fps=24, end=360)        # one continuous move
    camrig.cuts(scene, [(0.0, cam_a), (3.5, cam_b)], fps)   # several cameras, hard cuts

The maths below is plain Python (tests run without Blender); bake() and cuts() need bpy.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

Vec = tuple  # (x, y, z)
Anchor = Callable[[float], Vec] | None


@dataclass
class Beat:
    second: float
    cam: tuple  # (anchor, offset)
    aim: tuple  # (anchor, offset)
    lens: float = 35.0


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def scale(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def length(a):
    return math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)


def norm(a):
    n = length(a)
    return scale(a, 1.0 / n) if n > 1e-9 else (0.0, 0.0, -1.0)


def lerp(a, b, u):
    return add(a, scale(sub(b, a), u))


def slerp(a, b, u):
    """Spherical interpolation between two unit vectors."""
    dot = max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))
    om = math.acos(dot)
    if om < 1e-6:
        return b
    s = math.sin(om)
    return add(scale(a, math.sin((1 - u) * om) / s), scale(b, math.sin(u * om) / s))


def ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def point(spec, t):
    anchor, offset = spec
    base = anchor(t) if anchor else (0.0, 0.0, 0.0)
    return add(tuple(base), tuple(offset))


def path(points):
    """An anchor from waypoints [(second, (x, y, z)), ...], eased inside each segment.

    Use the same function to key the subject (blockkit.drive) and to anchor the camera, so both
    are exactly where the other expects them on every frame."""
    pts = sorted(points)

    def at(t):
        if t <= pts[0][0]:
            return tuple(pts[0][1])
        for (t0, p0), (t1, p1) in zip(pts, pts[1:], strict=False):
            if t <= t1:
                return lerp(tuple(p0), tuple(p1), ease((t - t0) / (t1 - t0)))
        return tuple(pts[-1][1])

    return at


def solve(beats, t):
    """Camera position, unit view direction and lens at time t (seconds)."""
    beats = sorted(beats, key=lambda b: b.second)
    i = max([j for j, b in enumerate(beats) if b.second <= t] or [0])
    j = min(i + 1, len(beats) - 1)
    b0, b1 = beats[i], beats[j]
    u = 0.0 if j == i else ease((t - b0.second) / (b1.second - b0.second))
    pos = lerp(point(b0.cam, t), point(b1.cam, t), u)
    d0 = norm(sub(point(b0.aim, t), pos))
    d1 = norm(sub(point(b1.aim, t), pos))
    return pos, slerp(d0, d1, u), b0.lens + (b1.lens - b0.lens) * u


def turn_rate(beats, fps, start, end):
    """Largest view turn per frame (degrees) over [start, end] seconds: the whip-pan check."""
    worst, prev = 0.0, None
    f = 0
    while start + f / fps <= end:
        _, d, _ = solve(beats, start + f / fps)
        if prev is not None:
            dot = max(-1.0, min(1.0, sum(x * y for x, y in zip(prev, d, strict=True))))
            worst = max(worst, math.degrees(math.acos(dot)))
        prev, f = d, f + 1
    return worst


def bake(cam, beats, fps=24, end=None, start=1, step=1, aim_name=None):
    """Key the camera object and a look-at empty from the beats (Track To constraint).

    Every frame by default: with step=2 the in-between frames are Bezier guesses, and a camera
    riding a fast subject keyed every frame drifts into it (a helicopter cabin, 50 m/s)."""
    import bpy

    sc = bpy.context.scene
    end = end or sc.frame_end
    aim = bpy.data.objects.new(aim_name or f"AIM_{cam.name}", None)
    sc.collection.objects.link(aim)
    c = cam.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
    frames = list(range(start, end + 1, step))
    if frames[-1] != end:
        frames.append(end)
    for f in frames:
        pos, d, lens = solve(beats, (f - 1) / fps)
        cam.location = pos
        cam.keyframe_insert("location", frame=f)
        aim.location = add(pos, scale(d, 20.0))
        aim.keyframe_insert("location", frame=f)
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=f)
    return aim


def cuts(sc, shots, fps=24):
    """Hard cuts: [(second, camera_object), ...] -> timeline markers bound to each camera."""
    for i, (s, cam) in enumerate(sorted(shots, key=lambda x: x[0])):
        m = sc.timeline_markers.new(f"S{(i + 1) * 10:03d}", frame=int(round(s * fps)) + 1)
        m.camera = cam
    sc.camera = sorted(shots, key=lambda x: x[0])[0][1]
