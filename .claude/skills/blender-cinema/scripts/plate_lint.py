#!/usr/bin/env python3
"""Plate QC for image-to-video. ffmpeg/ffprobe only. Exit 1 on failures.

python3 plate_lint.py packs/S010/start_0001.png [--profile packshot] [--move dolly_out]

Levels are measured on the central 70% x 70% crop (where the subject is), so an intentional
dark background is not punished; highlight clipping is measured on the whole frame.

Profiles (center crop):   YAVG min   crushed (<20, with YMIN < 6)   clipped (>252, whole frame)
  plate                       40          10%                            3%
  clay                        30          35%                            3%
  packshot (black bg)         15          70%                            6%
Always: aspect from the list, long edge >= 1280, center YAVG <= 215; for exit moves
(dolly_out, crash_zoom_in, crane_up) the subject must clear the 8% margin and stay under 92%
of the width. Warnings: subject touching the edge, low contrast (YHIGH - YLOW < 30).
Edge and margin use cropdetect against a dark background; on a light one they are reported
as not measurable, never guessed.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

ASPECTS = {"16:9": 16 / 9, "9:16": 9 / 16, "1:1": 1.0, "4:5": 4 / 5, "2.39:1": 2.39, "21:9": 21 / 9}
ASPECT_TOL = 0.01
MIN_LONG_EDGE = 1280
EXIT_MOVES = {"dolly_out", "crash_zoom_in", "crane_up"}
MARGIN, MAX_WIDTH = 0.08, 0.92
CENTER = "crop=iw*0.7:ih*0.7"
PROFILES = {
    "plate": {"yavg_min": 40, "crushed": 0.10, "clipped": 0.03},
    "clay": {"yavg_min": 30, "crushed": 0.35, "clipped": 0.03},
    "packshot": {"yavg_min": 15, "crushed": 0.70, "clipped": 0.06},
}


def ffprobe_size(path):
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0",
            path,
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    w, h = (int(v) for v in out.strip().split(",")[:2])
    return w, h


def signalstats(path, pre="null"):
    out = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            path,
            "-frames:v",
            "1",
            "-vf",
            f"{pre},format=gray,signalstats,metadata=print",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    ).stderr
    return {k: float(v) for k, v in re.findall(r"lavfi\.signalstats\.(Y\w+)=([\d.]+)", out)}


def gray_bytes(path, pre="null"):
    return subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            path,
            "-frames:v",
            "1",
            "-vf",
            f"{pre},scale=512:-2,format=gray",
            "-f",
            "rawvideo",
            "-",
        ],
        capture_output=True,
        check=True,
    ).stdout


def fraction(raw, test):
    return sum(1 for b in raw if test(b)) / max(len(raw), 1)


def content_box(path):
    """Bounding box of non-dark content (x, y, w, h) via cropdetect, or None."""
    out = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            path,
            "-frames:v",
            "1",
            "-vf",
            "cropdetect=limit=24:round=2:reset=0",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    ).stderr
    m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", out)
    if not m:
        return None
    w, h, x, y = (int(v) for v in m[-1])
    return x, y, w, h


def aspect_name(w, h):
    r = w / h
    for name, target in ASPECTS.items():
        if abs(r - target) / target <= ASPECT_TOL:
            return name
    return None


def lint(path, move=None, profile="plate"):
    p = PROFILES[profile]
    fails, warns = [], []
    w, h = ffprobe_size(path)
    asp = aspect_name(w, h)
    if not asp:
        fails.append(f"aspect {w}x{h} ({w / h:.3f}) not in {', '.join(ASPECTS)}")
    if max(w, h) < MIN_LONG_EDGE:
        fails.append(f"long edge {max(w, h)} < {MIN_LONG_EDGE}")

    st = signalstats(path, CENTER)
    yavg, ymin = st.get("YAVG", 0), st.get("YMIN", 0)
    if not p["yavg_min"] <= yavg <= 215:
        fails.append(f"center YAVG {yavg:.1f} outside {p['yavg_min']}-215 ({profile})")
    dark = fraction(gray_bytes(path, CENTER), lambda b: b < 20)
    if ymin < 6 and dark > p["crushed"]:
        fails.append(
            f"crushed blacks in center: {dark:.0%} under 20 > {p['crushed']:.0%} ({profile})"
        )
    clip = fraction(gray_bytes(path), lambda b: b > 252)
    if clip > p["clipped"]:
        fails.append(f"clipped highlights: {clip:.1%} over 252 > {p['clipped']:.0%} ({profile})")
    contrast = st.get("YHIGH", 0) - st.get("YLOW", 0)
    if contrast < 30:
        warns.append(f"low contrast in center: YHIGH-YLOW {contrast:.0f} < 30")

    box = content_box(path)
    full = box is None or (box[2] >= w - 4 and box[3] >= h - 4)
    if full:
        margin = "not measurable (background is not dark)"
        if move in EXIT_MOVES:
            warns.append(f"margin for {move}: {margin}; check the 8% margin by eye")
    else:
        x, y, bw, bh = box
        margin = f"subject box {bw}x{bh} at {x},{y}"
        if x <= 2 or y <= 2 or x + bw >= w - 2 or y + bh >= h - 2:
            warns.append("subject touches the frame edge")
        if move in EXIT_MOVES:
            mx, my = w * MARGIN, h * MARGIN
            inside = x >= mx and y >= my and x + bw <= w - mx and y + bh <= h - my
            if bw > w * MAX_WIDTH or not inside:
                fails.append(
                    f"no margin for {move}: subject {bw / w:.0%} wide, needs the 8% margin clear"
                )

    stats = {
        "size": [w, h],
        "aspect": asp,
        "profile": profile,
        "center_dark": round(dark, 4),
        "clipped": round(clip, 4),
        "margin": margin,
        **{k: st.get(k) for k in ("YMIN", "YLOW", "YAVG", "YHIGH", "YMAX")},
    }
    return fails, warns, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plates", nargs="+")
    ap.add_argument("--profile", choices=list(PROFILES), default="plate")
    ap.add_argument("--move")
    ap.add_argument("--json")
    a = ap.parse_args()
    report, failed = {}, False
    for path in a.plates:
        fails, warns, s = lint(path, a.move, a.profile)
        failed |= bool(fails)
        report[path] = {"fails": fails, "warns": warns, "stats": s}
        print(
            f"{path}: {s['size'][0]}x{s['size'][1]} {s['aspect']} [{a.profile}] center YAVG "
            f"{s['YAVG']:.1f}, dark {s['center_dark']:.0%}, clipped {s['clipped']:.1%}"
        )
        for f in fails:
            print(f"  [FAIL] {f}")
        for wn in warns:
            print(f"  [WARN] {wn}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)
    print("PLATE FAIL" if failed else "PLATE OK")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
