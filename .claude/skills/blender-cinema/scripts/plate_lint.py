#!/usr/bin/env python3
"""Plate QC for image-to-video. ffmpeg/ffprobe only. Exit 1 on failures.

python3 plate_lint.py packs/S010/start_0001.png [--move dolly_out] [--json qc/plate.json]

Fails: aspect outside the list, long edge < 1280, YAVG outside 40-215, YMIN < 6 with more
than 10% of pixels under 20 (crushed), YMAX > 252 (clipped), and for exit moves
(dolly_out, crash_zoom_in, crane_up) a subject wider than 92% or inside the 8% margin.
Warnings: subject touching the frame edge, low contrast (YHIGH - YLOW < 30).
Edge and air are measured with cropdetect against a dark background; on a light
background they are reported as not measurable, never guessed.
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


def signalstats(path):
    out = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            path,
            "-frames:v",
            "1",
            "-vf",
            "format=gray,signalstats,metadata=print",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    ).stderr
    return {k: float(v) for k, v in re.findall(r"lavfi\.signalstats\.(Y\w+)=([\d.]+)", out)}


def dark_fraction(path, below=20):
    raw = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            path,
            "-frames:v",
            "1",
            "-vf",
            "scale=512:-2,format=gray",
            "-f",
            "rawvideo",
            "-",
        ],
        capture_output=True,
        check=True,
    ).stdout
    return sum(1 for b in raw if b < below) / max(len(raw), 1)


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


def lint(path, move=None):
    fails, warns = [], []
    w, h = ffprobe_size(path)
    asp = aspect_name(w, h)
    if not asp:
        fails.append(f"aspect {w}x{h} ({w / h:.3f}) not in {', '.join(ASPECTS)}")
    if max(w, h) < MIN_LONG_EDGE:
        fails.append(f"long edge {max(w, h)} < {MIN_LONG_EDGE}")

    st = signalstats(path)
    yavg, ymin, ymax = st.get("YAVG", 0), st.get("YMIN", 0), st.get("YMAX", 0)
    if not 40 <= yavg <= 215:
        fails.append(f"YAVG {yavg:.1f} outside 40-215")
    dark = dark_fraction(path)
    if ymin < 6 and dark > 0.10:
        fails.append(f"crushed blacks: YMIN {ymin:.0f}, {dark:.0%} of pixels under 20")
    if ymax > 252:
        fails.append(f"clipped highlights: YMAX {ymax:.0f}")
    contrast = st.get("YHIGH", 0) - st.get("YLOW", 0)
    if contrast < 30:
        warns.append(f"low contrast: YHIGH-YLOW {contrast:.0f} < 30")

    box = content_box(path)
    full = box is None or (box[2] >= w - 4 and box[3] >= h - 4)
    if full:
        air = "not measurable (background is not dark)"
        if move in EXIT_MOVES:
            warns.append(f"air for {move}: {air}; check the 8% margin by eye")
    else:
        x, y, bw, bh = box
        touches = x <= 2 or y <= 2 or x + bw >= w - 2 or y + bh >= h - 2
        air = f"subject box {bw}x{bh} at {x},{y}"
        if touches:
            warns.append("subject touches the frame edge")
        if move in EXIT_MOVES:
            mx, my = w * MARGIN, h * MARGIN
            inside = x >= mx and y >= my and x + bw <= w - mx and y + bh <= h - my
            if bw > w * MAX_WIDTH or not inside:
                fails.append(
                    f"no air for {move}: subject {bw / w:.0%} wide, needs the 8% margin clear"
                )

    stats = {
        "size": [w, h],
        "aspect": asp,
        "dark_fraction": round(dark, 4),
        "air": air,
        **{k: st.get(k) for k in ("YMIN", "YLOW", "YAVG", "YHIGH", "YMAX")},
    }
    return fails, warns, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plates", nargs="+")
    ap.add_argument("--move")
    ap.add_argument("--json")
    a = ap.parse_args()
    report, failed = {}, False
    for p in a.plates:
        fails, warns, stats = lint(p, a.move)
        failed |= bool(fails)
        report[p] = {"fails": fails, "warns": warns, "stats": stats}
        print(
            f"{p}: {stats['size'][0]}x{stats['size'][1]} {stats['aspect']} "
            f"YAVG {stats['YAVG']:.1f} YMIN {stats['YMIN']:.0f} YMAX {stats['YMAX']:.0f}"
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
    main()
