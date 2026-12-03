#!/usr/bin/env python3
"""Motion from physics, not hand-keyed curves. Pure Python: no bpy, no numpy.

python3 motion.py --rig vehicle --waypoints "0,-20,0;0,0,0;15,10,0" --fps 24 --json out.json

A path through waypoints (centripetal Catmull-Rom), then a speed profile that real things obey:
never faster than vmax, never more lateral acceleration than the rig can hold in a curve
(v <= sqrt(a_lat / curvature)), accelerate and brake within limits (forward and backward pass).
Time follows from the speed, so curves slow it down and straights let it run.

Per frame, the rig's attitude comes from its acceleration:
  vehicle  heading along the velocity, body pitches under braking and rolls out of turns,
           wheels spin by distance / radius, front wheels steer by atan(wheelbase * yaw rate / v)
  drone    thrust axis = acceleration + gravity (it tilts into a speed-up, flares when braking),
           nose along the velocity, props spinning
  object   heading along the velocity, pitch from the climb, bank like an aircraft (atan(a_lat/g))
The camera: keep (the composed camera stays, the subject crosses the frame), track (fixed
position, aims at the subject through a critically damped spring: a human operator's lag) or
chase (follows behind and above through a spring). Shake: seeded handheld-like noise.
motion_data() is what sound.py reads: distance, radial speed, pan and throttle per frame.
"""

from __future__ import annotations

import argparse
import json
import math
import random

G = 9.81
# per rig at its reference size (metres): vmax m/s, a_acc, a_brake, a_lat m/s^2
RIGS = {
    "vehicle": {"size": 4.5, "vmax": 14.0, "a_acc": 3.0, "a_brake": 6.0, "a_lat": 4.0},
    "drone": {"size": 0.35, "vmax": 22.0, "a_acc": 14.0, "a_brake": 16.0, "a_lat": 18.0},
    "object": {"size": 1.0, "vmax": 3.0, "a_acc": 2.0, "a_brake": 2.0, "a_lat": 3.0},
}
VARIANTS = {  # scale of speed and accelerations, camera shake amount
    "calm": (0.6, 0.5),
    "normal": (1.0, 1.0),
    "aggressive": (1.5, 1.6),
}
SHAKE = {  # degrees (pitch, yaw, roll) amplitude and frequency band in Hz
    "none": ((0.0, 0.0, 0.0), (0.0, 0.0)),
    "tripod": ((0.03, 0.03, 0.01), (0.2, 1.0)),
    "handheld": ((0.35, 0.3, 0.2), (0.4, 6.0)),
    "shoulder": ((0.2, 0.2, 0.25), (0.3, 3.0)),
    "vehicle": ((0.45, 0.25, 0.35), (2.0, 12.0)),
}
FORWARD = {"+y": 0.0, "-y": 180.0, "+x": 90.0, "-x": -90.0}  # yaw turning the model's front to +Y


# ---------------------------------------------------------------- vectors


def add(a, b):
    return tuple(x + y for x, y in zip(a, b, strict=True))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b, strict=True))


def mul(a, k):
    return tuple(x * k for x in a)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    return math.sqrt(dot(a, a))


def unit(a, fallback=(0.0, 1.0, 0.0)):
    n = norm(a)
    return mul(a, 1 / n) if n > 1e-9 else fallback


# ---------------------------------------------------------------- path


def catmull_rom(points, samples=64):
    """Centripetal Catmull-Rom through every point (no cusps, no overshoot loops)."""
    if len(points) < 2:
        raise ValueError("a path needs at least two waypoints")
    pts = [tuple(map(float, p)) for p in points]
    ext = [add(pts[0], sub(pts[0], pts[1]))] + pts + [add(pts[-1], sub(pts[-1], pts[-2]))]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        t0 = 0.0
        t1 = t0 + max(norm(sub(p1, p0)), 1e-6) ** 0.5
        t2 = t1 + max(norm(sub(p2, p1)), 1e-6) ** 0.5
        t3 = t2 + max(norm(sub(p3, p2)), 1e-6) ** 0.5
        for j in range(samples):
            t = t1 + (t2 - t1) * j / samples

            def lerp(a, b, ta, tb, t=t):
                return add(mul(a, (tb - t) / (tb - ta)), mul(b, (t - ta) / (tb - ta)))

            a1, a2, a3 = lerp(p0, p1, t0, t1), lerp(p1, p2, t1, t2), lerp(p2, p3, t2, t3)
            b1, b2 = lerp(a1, a2, t0, t2), lerp(a2, a3, t1, t3)
            out.append(lerp(b1, b2, t1, t2))
    out.append(pts[-1])
    return out


def arc_lengths(poly):
    s = [0.0]
    for a, b in zip(poly, poly[1:], strict=False):
        s.append(s[-1] + norm(sub(b, a)))
    return s


def curvature(poly):
    """Unsigned curvature per vertex (circle through three neighbours)."""
    k = [0.0] * len(poly)
    for i in range(1, len(poly) - 1):
        a, b, c = poly[i - 1], poly[i], poly[i + 1]
        ab, bc, ca = norm(sub(b, a)), norm(sub(c, b)), norm(sub(a, c))
        area2 = norm(cross(sub(b, a), sub(c, a)))
        k[i] = 0.0 if ab * bc * ca < 1e-12 else 2 * area2 / (ab * bc * ca)
    if len(k) > 2:
        k[0], k[-1] = k[1], k[-2]
    return k


def speed_profile(s, k, vmax, a_acc, a_brake, a_lat, v_start=None, v_end=None):
    """Fastest speed per vertex inside every limit. v_start/v_end None = at the curve limit
    (a flying start or exit), 0 = from or to a standstill."""
    lim = [min(vmax, math.sqrt(a_lat / ki)) if ki > 1e-9 else vmax for ki in k]
    v = lim[:]
    if v_start is not None:
        v[0] = min(v[0], v_start)
    if v_end is not None:
        v[-1] = min(v[-1], v_end)
    for i in range(1, len(v)):
        v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * a_acc * (s[i] - s[i - 1])))
    for i in range(len(v) - 2, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * a_brake * (s[i + 1] - s[i])))
    return v


def times(s, v, v_floor=0.05):
    t = [0.0]
    for i in range(1, len(s)):
        vm = max((v[i] + v[i - 1]) / 2, v_floor)
        t.append(t[-1] + (s[i] - s[i - 1]) / vm)
    return t


def sample(poly, t, fps, seconds=None, v=None):
    """Positions at each frame time; holds the last point when the path ends early. With the
    speeds `v` each segment is crossed at constant acceleration (a stop really stops)."""
    total = t[-1]
    n = max(2, round((seconds if seconds else total) * fps))
    out, j = [], 0
    for f in range(n):
        tf = f / fps
        while j < len(t) - 2 and t[j + 1] < tf:
            j += 1
        if tf >= total:
            out.append(poly[-1])
            continue
        dt = max(t[j + 1] - t[j], 1e-9)
        tau = min(max(tf - t[j], 0.0), dt)
        if v is not None and v[j] + v[j + 1] > 1e-9:
            v0, v1 = v[j], v[j + 1]
            u = (v0 * tau + 0.5 * (v1 - v0) / dt * tau * tau) / ((v0 + v1) / 2 * dt)
        else:
            u = tau / dt
        out.append(add(poly[j], mul(sub(poly[j + 1], poly[j]), min(max(u, 0.0), 1.0))))
    return out


def derivatives(pos, fps):
    """Velocity and acceleration per frame (central differences, smoothed acceleration)."""
    n = len(pos)
    vel = []
    for i in range(n):
        a, b = pos[max(i - 1, 0)], pos[min(i + 1, n - 1)]
        dt = (min(i + 1, n - 1) - max(i - 1, 0)) / fps
        vel.append(mul(sub(b, a), 1 / dt) if dt else (0.0, 0.0, 0.0))
    acc = []
    for i in range(n):
        a, b = vel[max(i - 1, 0)], vel[min(i + 1, n - 1)]
        dt = (min(i + 1, n - 1) - max(i - 1, 0)) / fps
        acc.append(mul(sub(b, a), 1 / dt) if dt else (0.0, 0.0, 0.0))
    return vel, smooth(acc, 2)


def smooth(vecs, r):
    n = len(vecs)
    out = []
    for i in range(n):
        win = vecs[max(0, i - r) : min(n, i + r + 1)]
        out.append(tuple(sum(v[d] for v in win) / len(win) for d in range(3)))
    return out


def trajectory(waypoints, rig="vehicle", size=None, fps=24, seconds=None, variant="normal",
               vmax=None, v_start=None, v_end=None):  # fmt: skip
    """Everything per frame: pos, vel, acc, speed, distance travelled."""
    spec = dict(RIGS[rig])
    scale = (size or spec["size"]) / spec["size"]  # same body lengths per second at any size
    kv, _ = VARIANTS[variant]
    lim = {k: spec[k] * scale * kv for k in ("vmax", "a_acc", "a_brake", "a_lat")}
    if vmax:
        lim["vmax"] = vmax
    if rig == "vehicle":
        waypoints = [(p[0], p[1], waypoints[0][2]) for p in waypoints]  # on the ground
    poly = catmull_rom(waypoints)
    s = arc_lengths(poly)
    v = speed_profile(s, curvature(poly), lim["vmax"], lim["a_acc"], lim["a_brake"], lim["a_lat"],
                      v_start, v_end)  # fmt: skip
    t = times(s, v)
    pos = sample(poly, t, fps, seconds, v)
    vel, acc = derivatives(pos, fps)
    dist = [0.0]
    for a, b in zip(pos, pos[1:], strict=False):
        dist.append(dist[-1] + norm(sub(b, a)))
    return {
        "fps": fps,
        "rig": rig,
        "variant": variant,
        "limits": {k: round(x, 3) for k, x in lim.items()},
        "path_length": round(s[-1], 3),
        "path_seconds": round(t[-1], 3),
        "pos": pos,
        "vel": vel,
        "acc": acc,
        "speed": [norm(x) for x in vel],
        "dist": dist,
    }


# ---------------------------------------------------------------- attitude


def mat_to_quat(x, y, z):
    """Rotation matrix with columns x, y, z (unit, right-handed) -> quaternion (w, x, y, z)."""
    m00, m01, m02 = x[0], y[0], z[0]
    m10, m11, m12 = x[1], y[1], z[1]
    m20, m21, m22 = x[2], y[2], z[2]
    tr = m00 + m11 + m22
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = (0.25 * s, (m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s)
    elif m00 > m11 and m00 > m22:
        s = math.sqrt(1.0 + m00 - m11 - m22) * 2
        q = ((m21 - m12) / s, 0.25 * s, (m01 + m10) / s, (m02 + m20) / s)
    elif m11 > m22:
        s = math.sqrt(1.0 + m11 - m00 - m22) * 2
        q = ((m02 - m20) / s, (m01 + m10) / s, 0.25 * s, (m12 + m21) / s)
    else:
        s = math.sqrt(1.0 + m22 - m00 - m11) * 2
        q = ((m10 - m01) / s, (m02 + m20) / s, (m12 + m21) / s, 0.25 * s)
    n = math.sqrt(sum(c * c for c in q))
    return tuple(c / n for c in q)


def quat_mul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    )


def quat_z(deg):
    h = math.radians(deg) / 2
    return (math.cos(h), 0.0, 0.0, math.sin(h))


def continuous(quats):
    """Flip signs so consecutive quaternions stay on the same hemisphere (no interpolation spin)."""
    out = [quats[0]]
    for q in quats[1:]:
        out.append(tuple(-c for c in q) if dot(q, out[-1]) < 0 else q)
    return out


def frame_from(forward, up):
    """Orthonormal (right, forward, up) with forward as close as possible to `forward`."""
    z = unit(up, (0.0, 0.0, 1.0))
    y = unit(sub(forward, mul(z, dot(forward, z))), None)
    if y is None:
        y = unit(cross(z, (1.0, 0.0, 0.0)))
    x = cross(y, z)
    return x, y, z


def headings(tr, min_speed=0.3):
    """Horizontal travel direction per frame, held through stops."""
    out, last = [], None
    for v in tr["vel"]:
        h = (v[0], v[1], 0.0)
        if norm(h) > min_speed:
            last = unit(h)
        out.append(last)
    first = next((h for h in out if h), (0.0, 1.0, 0.0))
    return [h or first for h in out]


def lateral_long(tr, hd):
    """(longitudinal, lateral) acceleration in the rig's frame; lateral > 0 = turning left."""
    lon, lat = [], []
    for a, h in zip(tr["acc"], hd, strict=True):
        left = (-h[1], h[0], 0.0)
        lon.append(dot(a, h))
        lat.append(dot(a, left))
    return lon, lat


def attitude(tr, rig, forward="-y", size=None, wheelbase=None, wheel_radius=None):
    """Per frame: quaternion (w, x, y, z) of the rig, plus wheel or prop angles."""
    hd = headings(tr)
    lon, lat = lateral_long(tr, hd)
    off = quat_z(FORWARD[forward])
    size = size or RIGS[rig]["size"]
    quats, extra = [], {}
    if rig == "drone":
        max_tilt = math.radians(55)
        for a, h in zip(tr["acc"], hd, strict=True):
            horiz = (a[0], a[1], 0.0)
            hn = norm(horiz)
            cap = math.tan(max_tilt) * (G + a[2])
            if hn > cap > 0:
                horiz = mul(horiz, cap / hn)
            thrust = (horiz[0], horiz[1], G + a[2])
            quats.append(quat_mul(mat_to_quat(*frame_from(h, thrust)), off))
        thr = [min(1.0, max(0.0, norm((a[0], a[1], G + a[2])) / (2 * G))) for a in tr["acc"]]
        extra["throttle"] = thr
        extra["prop_angle"] = [0.0]
        for t in thr[1:]:
            extra["prop_angle"].append(
                extra["prop_angle"][-1] + (40 + 120 * t) / tr["fps"] * 2 * math.pi
            )
    elif rig == "vehicle":
        k_pitch, k_roll = 0.012, 0.010  # rad per m/s^2: about 3 degrees of roll at 0.5 g
        wb = wheelbase or size * 0.6
        r = wheel_radius or size * 0.075
        steer, spin = [], []
        prev = None
        for i, (h, lo, la) in enumerate(zip(hd, lon, lat, strict=True)):
            pitch = max(-0.06, min(0.06, k_pitch * lo))  # nose dips under braking
            roll = max(-0.08, min(0.08, -k_roll * la))  # body leans out of the turn
            fwd = unit((h[0], h[1], math.sin(-pitch)))
            right = cross(fwd, (0.0, 0.0, 1.0))
            up = add((0.0, 0.0, 1.0), mul(right, math.sin(roll)))
            quats.append(quat_mul(mat_to_quat(*frame_from(fwd, up)), off))
            yaw = math.atan2(h[1], h[0])
            if prev is not None:
                dyaw = (yaw - prev + math.pi) % (2 * math.pi) - math.pi
                rate = dyaw * tr["fps"]
            else:
                rate = 0.0
            prev = yaw
            v = max(tr["speed"][i], 0.5)
            steer.append(max(-0.6, min(0.6, math.atan(wb * rate / v))))
            spin.append(tr["dist"][i] / r)
        extra.update(steer=smooth([(s, 0, 0) for s in steer], 2), wheel_spin=spin)
        extra["steer"] = [s[0] for s in extra["steer"]]
        extra["throttle"] = [max(0.0, min(1.0, 0.35 + lo / 6)) for lo in lon]
    else:
        for v, h, la in zip(tr["vel"], hd, lat, strict=True):
            climb = math.atan2(v[2], max(norm((v[0], v[1], 0.0)), 1e-6))
            bank = math.atan2(la, G)
            fwd = unit((h[0] * math.cos(climb), h[1] * math.cos(climb), math.sin(climb)))
            right = cross(fwd, (0.0, 0.0, 1.0))
            up = add((0.0, 0.0, 1.0), mul(unit(right), -math.sin(bank)))
            quats.append(quat_mul(mat_to_quat(*frame_from(fwd, up)), off))
        extra["throttle"] = [max(0.0, min(1.0, 0.3 + lo / 4)) for lo in lon]
    return continuous(quats), extra


# ---------------------------------------------------------------- camera


def spring(xs, omega, fps, x0=None):
    """Critically damped follow of a target sequence (vectors): lag without overshoot."""
    dt = 1 / fps
    x = tuple(x0 if x0 is not None else xs[0])
    v = (0.0,) * len(x)
    out = []
    for tgt in xs:
        f = 1 + 2 * dt * omega
        oo = omega * omega
        hoo, hhoo = dt * oo, dt * dt * oo
        inv = 1 / (f + hhoo)
        nx = tuple(
            (f * xi + dt * vi + hhoo * ti) * inv for xi, vi, ti in zip(x, v, tgt, strict=True)
        )
        nv = tuple((vi + hoo * (ti - xi)) * inv for xi, vi, ti in zip(x, v, tgt, strict=True))
        x, v = nx, nv
        out.append(x)
    return out


def camera_path(tr, mode, cam_pos, cam_target, size, omega=3.0):
    """(camera positions, aim points) per frame. keep: unchanged; track: fixed position, aim
    follows the subject with an operator's lag; chase: behind and above, both sprung."""
    n = len(tr["pos"])
    if mode == "keep":
        return [cam_pos] * n, [cam_target] * n
    centre = [add(p, (0.0, 0.0, size * 0.3)) for p in tr["pos"]]
    if mode == "track":
        return [cam_pos] * n, spring(centre, omega, tr["fps"], x0=cam_target)
    if mode == "chase":
        hd = headings(tr)
        want = [
            add(add(p, mul(h, -2.6 * size)), (0.0, 0.0, 0.9 * size))
            for p, h in zip(tr["pos"], hd, strict=True)
        ]
        look = [add(c, mul(h, 1.5 * size)) for c, h in zip(centre, hd, strict=True)]
        return spring(want, omega * 1.3, tr["fps"]), spring(look, omega * 2, tr["fps"])
    raise ValueError(f"camera mode {mode!r}: keep, track or chase")


def shake(n, fps, style="handheld", amount=1.0, seed=0):
    """(pitch, yaw, roll) in degrees per frame: a few seeded sines across the style's band,
    so it reads as a hand, not as jitter. Deterministic for a seed."""
    amp, (f_lo, f_hi) = SHAKE[style]
    if amount <= 0 or not any(amp):
        return [(0.0, 0.0, 0.0)] * n
    rng = random.Random(seed)
    axes = []
    for a in amp:
        comps = []
        for _ in range(5):
            f = math.exp(rng.uniform(math.log(max(f_lo, 0.05)), math.log(max(f_hi, 0.1))))
            comps.append((f, rng.uniform(0, 2 * math.pi), 1 / math.sqrt(f)))  # pink-ish
        norm_k = 1 / math.sqrt(sum(w * w for _, _, w in comps) / 2)
        axes.append((a * amount * norm_k, comps))
    return [
        tuple(
            a * sum(w * math.sin(2 * math.pi * f * i / fps + ph) for f, ph, w in comps)
            for a, comps in axes
        )
        for i in range(n)
    ]


# ---------------------------------------------------------------- sound data


def motion_data(tr, cam_pos, cam_aim, extra):
    """What sound.py needs per frame: distance, radial speed (+ receding), pan -1..1, throttle."""
    frames = []
    prev_d = None
    for i, (p, v) in enumerate(zip(tr["pos"], tr["vel"], strict=True)):
        c = cam_pos[i]
        rel = sub(p, c)
        d = max(norm(rel), 1e-3)
        radial = dot(v, mul(rel, 1 / d))
        fwd = unit(sub(cam_aim[i], c))
        right = unit(cross(fwd, (0.0, 0.0, 1.0)), (1.0, 0.0, 0.0))
        pan = max(-1.0, min(1.0, dot(mul(rel, 1 / d), right) * 1.4))
        frames.append(
            {
                "t": round(i / tr["fps"], 4),
                "distance": round(d, 4),
                "radial": round(radial, 4),
                "pan": round(pan, 4),
                "speed": round(tr["speed"][i], 4),
                "throttle": round(extra.get("throttle", [0.5] * len(tr["pos"]))[i], 4),
                "approach": prev_d is not None and d < prev_d,
            }
        )
        prev_d = d
    closest = min(range(len(frames)), key=lambda i: frames[i]["distance"])
    return {"fps": tr["fps"], "rig": tr["rig"], "closest_frame": closest, "frames": frames}


# ---------------------------------------------------------------- path presets


PATHS = ("pass_by", "approach", "depart", "s_curve", "flyover")


def preset_path(name, cam, mark, size, rig="vehicle"):
    """Waypoints relative to the camera and the subject's mark (where it was framed).
    pass_by crosses the frame through the mark; approach ends on the mark; depart starts
    on it; s_curve snakes toward the camera through the mark; flyover (drones) comes over
    the camera and through the mark. Returns (waypoints, v_start, v_end)."""
    f = unit((mark[0] - cam[0], mark[1] - cam[1], 0.0))
    r = cross(f, (0.0, 0.0, 1.0))
    up = (0.0, 0.0, 1.0)
    d = max(norm((mark[0] - cam[0], mark[1] - cam[1], 0.0)), 2 * size)
    wide = max(1.3 * d, 6 * size)

    def at(rf, ff, uf=0.0):
        return add(add(add(mark, mul(r, rf)), mul(f, ff)), mul(up, uf))

    if name == "pass_by":
        return (
            [
                at(-wide, 0.25 * d),
                at(-0.3 * wide, 0.05 * d),
                at(0, 0),
                at(0.3 * wide, 0.05 * d),
                at(wide, 0.25 * d),
            ],
            None,
            None,
        )
    if name == "approach":
        return [at(-0.25 * d, 2.5 * d), at(0.15 * d, 1.2 * d), at(0, 0)], None, 0.0
    if name == "depart":
        return [at(0, 0), at(0.15 * d, 1.2 * d), at(-0.25 * d, 2.5 * d)], 0.0, None
    if name == "s_curve":
        return (
            [
                at(-0.5 * d, 2.2 * d),
                at(0.4 * d, 1.4 * d),
                at(-0.3 * d, 0.6 * d),
                at(0, 0),
                at(0.6 * d, -0.5 * d),
            ],
            None,
            None,
        )
    if name == "flyover":
        h = max(size * 4, 0.3 * d)
        return (
            [
                at(0, -1.7 * d, 1.3 * h),  # behind the camera
                at(0, -1.0 * d, h),  # over it
                at(0, -0.4 * d, 0.6 * h),
                at(0, 0, 0.3 * size),
                at(0.2 * d, 1.5 * d, 1.2 * h),
            ],
            None,
            None,
        )
    raise ValueError(f"path {name!r}: {', '.join(PATHS)}")


def parse_waypoints(text):
    pts = [tuple(float(c) for c in p.split(",")) for p in text.replace(" ", "").split(";") if p]
    if any(len(p) != 3 for p in pts):
        raise ValueError("waypoints: x,y,z;x,y,z;... in metres")
    return pts


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rig", choices=list(RIGS), default="vehicle")
    ap.add_argument("--waypoints", required=True, help="x,y,z;x,y,z;... in metres")
    ap.add_argument("--size", type=float)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--variant", choices=list(VARIANTS), default="normal")
    ap.add_argument("--json")
    a = ap.parse_args()
    tr = trajectory(parse_waypoints(a.waypoints), a.rig, a.size, a.fps, a.seconds, a.variant)
    top = max(tr["speed"])
    print(
        f"{a.rig} {a.variant}: path {tr['path_length']:.1f} m in {tr['path_seconds']:.2f} s, "
        f"top speed {top:.1f} m/s ({top * 3.6:.0f} km/h), {len(tr['pos'])} frames"
    )
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(tr, f)


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
