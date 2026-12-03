#!/usr/bin/env python3
"""Contact sheet: several renders side by side, lettered, in one image. ffmpeg only.

python3 contact_sheet.py A.png B.png C.png D.png --labels "A frontal" "B low wide" ... --out sheet.jpg

Every cell is scaled to the same size (--cell-width, the first image's aspect) and laid out
in a grid (--cols, default 2). Labels are drawn when this ffmpeg has drawtext and a font;
otherwise the sheet is written without them and sheet.json still says which cell is which.
One sheet is what Claude and the person look at to choose: one image, not four.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess

import imgstats


def size(path: str) -> tuple[int, int]:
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


def escape(text: str) -> str:
    """drawtext text= value: escape the filtergraph and drawtext special characters."""
    for ch in ("\\", ":", "'", ",", "%", "[", "]", ";"):
        text = text.replace(ch, "\\" + ch)
    return text


def graph(n: int, cols: int, cw: int, ch: int, labels: list[str] | None) -> str:
    rows = math.ceil(n / cols)
    parts, names = [], []
    for i in range(n):
        f = (
            f"[{i}:v]scale={cw}:{ch}:force_original_aspect_ratio=decrease,"
            f"pad={cw}:{ch}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,format=rgb24"
        )
        if labels:
            fs = max(14, ch // 14)
            f += (
                f",drawtext=text='{escape(labels[i])}':x={fs // 2}:y={fs // 2}:fontsize={fs}"
                f":fontcolor=white:box=1:boxcolor=black@0.6:boxborderw={fs // 3}"
            )
        parts.append(f + f"[c{i}]")
        names.append(f"[c{i}]")
    for j in range(n, rows * cols):  # empty cells keep the grid rectangular
        parts.append(f"color=c=black:s={cw}x{ch}:d=1,format=rgb24[c{j}]")
        names.append(f"[c{j}]")
    if rows * cols == 1:
        return ";".join(parts) + ";[c0]null[out]"
    layout = "|".join(f"{(j % cols) * cw}_{(j // cols) * ch}" for j in range(rows * cols))
    parts.append(f"{''.join(names)}xstack=inputs={rows * cols}:layout={layout}[out]")
    return ";".join(parts)


def build(
    images: list[str],
    out: str,
    labels: list[str] | None = None,
    cols: int = 2,
    cell_width: int = 640,
    aspect_from: int = 0,
) -> dict:
    if not images:
        raise ValueError("contact sheet: no images")
    if labels and len(labels) != len(images):
        raise ValueError("contact sheet: one label per image")
    labels = labels or [chr(65 + i) for i in range(len(images))]
    cols = max(1, min(cols, len(images)))
    w, h = size(images[aspect_from])  # every cell takes this image's aspect
    cw = cell_width - cell_width % 2
    ch = round(cw * h / w / 2) * 2
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    base = ["ffmpeg", "-v", "error", "-y"]
    for p in images:
        base += ["-i", p]
    drawn = True
    for with_labels in (True, False):
        cmd = base + [
            "-filter_complex",
            graph(len(images), cols, cw, ch, labels if with_labels else None),
            "-map",
            "[out]",
            "-frames:v",
            "1",
            "-q:v",
            "3",
            out,
        ]
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode == 0:
            drawn = with_labels
            break
    else:
        raise RuntimeError(f"ffmpeg could not build the sheet: {p.stderr.strip()[-300:]}")
    cells = [
        {
            "label": labels[i],
            "image": os.path.abspath(images[i]),
            "x": (i % cols) * cw,
            "y": (i // cols) * ch,
        }
        for i in range(len(images))
    ]
    meta = {
        "sheet": os.path.abspath(out),
        "cell": [cw, ch],
        "cols": cols,
        "labels_drawn": drawn,
        "cells": cells,
    }
    with open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return meta


def side_by_side(left: str, right: str, out: str, labels=("reference", "render")) -> dict:
    """Reference next to the render, both at the render's aspect: the stage comparison."""
    return build([left, right], out, list(labels), cols=2, aspect_from=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("images", nargs="+")
    ap.add_argument("--labels", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cols", type=int, default=2)
    ap.add_argument("--cell-width", type=int, default=640)
    a = ap.parse_args()
    meta = build(a.images, a.out, a.labels, a.cols, a.cell_width)
    note = "" if meta["labels_drawn"] else " (no labels: this ffmpeg has no drawtext/font)"
    print(f"sheet {len(a.images)} cell(s) -> {meta['sheet']}{note}")
    img = imgstats.load(meta["sheet"], 32)
    if imgstats.value_stats(img)["mean"] < 0.01:
        print("WARN the sheet is black: check the input renders")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
