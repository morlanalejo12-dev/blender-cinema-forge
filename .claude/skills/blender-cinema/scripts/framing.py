#!/usr/bin/env python3
"""Framing math, pure Python (no bpy). Lengths in metres, lenses and sensors in mm.

Blender with sensor_fit AUTO/HORIZONTAL on a landscape frame fits sensor_width to the
image width; the vertical sensor is sensor_width * res_y / res_x, never sensor_height.

python3 framing.py --subject-h 0.25 --lens 85 --fill 0.72        # distance for a framing
python3 framing.py --lens 50                                       # FOV and max pan speed
"""

from __future__ import annotations

import argparse
import math

PAN_CROSSING_S = 7.0  # RED: no faster than one image width every 7 s at 24 fps, 180 deg


def vertical_sensor(sensor_width: float, res_x: int, res_y: int) -> float:
    """Sensor height in mm with Blender's AUTO fit: sensor_width spans the longer image side."""
    return sensor_width * res_y / res_x if res_x >= res_y else sensor_width


def horizontal_sensor(sensor_width: float, res_x: int, res_y: int) -> float:
    """Sensor width in mm across the image width (AUTO fit; narrower than 36 in portrait)."""
    return sensor_width if res_x >= res_y else sensor_width * res_x / res_y


def distance_for_framing(subject_h, lens_mm, fill, sensor_width, res_x, res_y) -> float:
    """Camera-to-subject distance so subject_h fills `fill` of the frame height."""
    frame_h = subject_h / fill
    return frame_h * lens_mm / vertical_sensor(sensor_width, res_x, res_y)


def fov_deg(sensor_width: float, lens_mm: float) -> float:
    return math.degrees(2 * math.atan(sensor_width / (2 * lens_mm)))


def lens_for_fov(sensor_width: float, fov: float) -> float:
    return sensor_width / (2 * math.tan(math.radians(fov) / 2))


def dolly_zoom_lens(f1: float, d1: float, d2: float) -> float:
    """Focal length at distance d2 that keeps the subject the same size as f1 at d1."""
    return f1 * d2 / d1


def forced_perspective_exaggeration(distance: float, delta: float) -> float:
    """Apparent scale of something delta metres closer than a reference at `distance`."""
    return distance / (distance - delta)


def max_pan_deg_s(sensor_width: float, lens_mm: float, crossing_s: float = PAN_CROSSING_S) -> float:
    """Judder limit for pans and orbits: one horizontal FOV per `crossing_s` seconds."""
    return fov_deg(sensor_width, lens_mm) / crossing_s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lens", type=float, required=True)
    ap.add_argument("--sensor", type=float, default=36.0)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--subject-h", type=float)
    ap.add_argument("--fill", type=float, default=0.72)
    a = ap.parse_args()
    rx, ry = (int(v) for v in a.res.lower().split("x"))
    print(
        f"hfov {fov_deg(a.sensor, a.lens):.2f} deg  vsensor {vertical_sensor(a.sensor, rx, ry):.2f} mm"
    )
    print(f"max pan/orbit {max_pan_deg_s(a.sensor, a.lens):.2f} deg/s")
    if a.subject_h:
        d = distance_for_framing(a.subject_h, a.lens, a.fill, a.sensor, rx, ry)
        print(f"distance {d:.4f} m for {a.subject_h} m at {a.fill:.0%} of frame height")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
