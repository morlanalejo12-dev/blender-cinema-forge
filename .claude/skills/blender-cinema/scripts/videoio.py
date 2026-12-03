"""Read real pixels and real timestamps from a local video with ffmpeg. No network, no numpy."""

from __future__ import annotations

import json
import os
import subprocess
from fractions import Fraction


def probe(path):
    """Size as displayed, rate and the timestamp of every frame."""
    if "://" in path:
        raise SystemExit(f"{path}: only local files are accepted")
    if not os.path.isfile(path):
        raise SystemExit(f"{path}: video not found")
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames", "-show_streams"]
    cmd += ["-show_entries", "frame=best_effort_timestamp_time"]
    cmd += [
        "-show_entries",
        "stream=width,height,r_frame_rate,codec_name:stream_side_data=rotation",
    ]
    cmd += ["-of", "json", os.path.abspath(path)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    try:
        info = json.loads(p.stdout)
        s = info["streams"][0]
        times = [float(f["best_effort_timestamp_time"]) for f in info["frames"]]
        rate = Fraction(s["r_frame_rate"])
    except (ValueError, KeyError, IndexError, ZeroDivisionError):
        raise SystemExit(f"{path}: not a readable video ({p.stderr.strip()[:200]})") from None
    if not times or rate <= 0:
        raise SystemExit(f"{path}: the video has no frames")
    w, h = s["width"], s["height"]
    turn = next((d["rotation"] for d in s.get("side_data_list", []) if "rotation" in d), 0)
    if abs(int(turn)) % 180 == 90:
        w, h = h, w
    gaps = [b - a for a, b in zip(times, times[1:], strict=False)]
    step = float(1 / rate)
    return {
        "width": w,
        "height": h,
        "fps": str(rate),
        "frames": len(times),
        "times": [t - times[0] for t in times],
        "constant_rate": all(abs(g - step) <= 0.1 * step + 0.0011 for g in gaps),
        "codec": s.get("codec_name"),
    }


def grey(path, width, height):
    """Every frame as bytes of width*height grey pixels."""
    cmd = ["ffmpeg", "-v", "error", "-i", os.path.abspath(path), "-map", "0:v:0"]
    cmd += ["-vf", f"scale={width}:{height}:flags=area,format=gray", "-fps_mode", "passthrough"]
    p = subprocess.run(cmd + ["-f", "rawvideo", "-"], capture_output=True)
    size = width * height
    if p.returncode or len(p.stdout) % size:
        raise SystemExit(f"{path}: ffmpeg could not decode it ({p.stderr.decode()[:200]})")
    return [p.stdout[i : i + size] for i in range(0, len(p.stdout), size)]
