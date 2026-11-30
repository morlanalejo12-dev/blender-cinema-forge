#!/usr/bin/env python3
"""Breakdown video for socials: the result on top, the colour-ID previz, its legend and the
numbered reference images below. 1080x1920.

python3 breakdown.py --plan plan.json --previz previz.mp4 --result result.mp4 --out breakdown.mp4 \
    [--model "SEEDANCE 2.5"] [--refs DIR]

Without --result the previz takes the top slot, to check the layout before generating.
Reference images are read from --refs (default: the plan's folder) at the paths in plan.json;
a missing one is drawn as a numbered empty frame.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

W, H = 1080, 1920
FONT = {
    "win32": "C\\:/Windows/Fonts/arialbd.ttf",
    "darwin": "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
}.get(sys.platform, "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height:format=duration", "-of", "json", path],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    j = json.loads(out)
    s = j["streams"][0]
    return s["width"], s["height"], float(j["format"]["duration"])


def esc(t):
    return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’")


def text(t, x, y, size, color="white"):
    return (
        f"drawtext=fontfile='{FONT}':text='{esc(t)}':x={x}:y={y}:fontsize={size}:fontcolor={color}"
    )


def layout(rw, rh):
    """Slots (x, y, w, h) for result and previz; vertical results sit side by side."""
    if rh > rw:  # 9:16 result: two tall panels
        pw = (W - 60) // 2
        ph = int(pw * rh / rw) // 2 * 2
        return (20, 70, pw, ph), (40 + pw, 70, pw, ph), 70 + ph + 40
    rh2 = int((W - 40) * rh / rw) // 2 * 2
    pw = 600
    ph = int(pw * rh / rw) // 2 * 2
    return (20, 70, W - 40, rh2), (20, 70 + rh2 + 70, pw, ph), 70 + rh2 + 70 + ph + 40


def build(a):
    p = json.load(open(a.plan, encoding="utf-8"))
    refs_dir = a.refs or os.path.dirname(os.path.abspath(a.plan))
    top = a.result or a.previz
    rw, rh, dur = probe(top)
    res_slot, pv_slot, y = layout(rw, rh)
    inputs = ["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:d={dur:.3f}:r=24", "-i", top]
    inputs += ["-i", a.previz]
    chain = [
        f"[1:v]scale={res_slot[2]}:{res_slot[3]},setsar=1[res]",
        f"[2:v]scale={pv_slot[2]}:{pv_slot[3]},setsar=1,tpad=stop_mode=clone:stop_duration=60[pv]",
        f"[0:v][res]overlay={res_slot[0]}:{res_slot[1]}:shortest=1[b0]",
        f"[b0][pv]overlay={pv_slot[0]}:{pv_slot[1]}:eof_action=repeat[b1]",
    ]
    draws = [
        text(a.model if a.result else "PREVIZ (no result yet)", res_slot[0], 22, 36),
        text("3D PREVIZ  Blender + Claude", pv_slot[0], pv_slot[1] - 44, 32),
    ]
    # legend: right of a horizontal previz, under the panels for a vertical one
    lx, ly = (pv_slot[0] + pv_slot[2] + 30, pv_slot[1]) if rh <= rw else (40, y)
    draws.append(text("COLOR = REFERENCE", lx, ly, 30))
    for i, m in enumerate(p["cast"]):
        yy = ly + 46 + i * 40
        hx = m["hex"].lstrip("#")
        draws.append(f"drawbox=x={lx}:y={yy}:w=26:h=26:color=0x{hx}@1:t=fill")
        ref = f"image {m['image']}" if m["image"] else "prompt only"
        draws.append(text(f"{m['label']}  ({ref})", lx + 40, yy, 26))
    if rh > rw:
        y = ly + 46 + len(p["cast"]) * 40 + 30
    # reference thumbnails: one row, as many as fit
    n = len(p["images"])
    tw = min(240, (W - 40 - 10 * (n - 1)) // max(n, 1))
    th = tw * 3 // 4
    draws.append(text("REFERENCES  Nano Banana Pro", 20, y, 32))
    ty = y + 46
    last, k = "b1", 2
    for i, im in enumerate(p["images"]):
        x = 20 + i * (tw + 10)
        f = os.path.join(refs_dir, im["file"])
        if os.path.exists(f):
            inputs += ["-loop", "1", "-i", f]
            k += 1
            chain.append(
                f"[{k}:v]scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},setsar=1[r{i}]"
            )
            chain.append(f"[{last}][r{i}]overlay={x}:{ty}:shortest=1[c{i}]")
            last = f"c{i}"
        else:
            draws.append(f"drawbox=x={x}:y={ty}:w={tw}:h={th}:color=0x333333@1:t=fill")
        draws.append(f"drawbox=x={x}:y={ty}:w={tw}:h={th}:color=white@0.6:t=2")
        draws.append(text(f"{im['n']}", x + 8, ty + 6, 26))
    chain.append(f"[{last}]{','.join(draws)},format=yuv420p[v]")
    return inputs, ";".join(chain), dur


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", required=True)
    ap.add_argument("--previz", required=True)
    ap.add_argument("--result")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="SEEDANCE 2.5", help="label over the result")
    ap.add_argument("--refs", help="folder the plan's refs/ paths are relative to")
    a = ap.parse_args()
    inputs, graph, dur = build(a)
    cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "[v]"]
    cmd += ["-t", f"{dur:.3f}", "-r", "24", "-c:v", "libx264", "-crf", "18"]
    cmd += ["-movflags", "+faststart", a.out]
    subprocess.run(cmd, check=True)
    print(f"breakdown: {a.out} ({dur:.1f} s)")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
