#!/usr/bin/env python3
"""Check the guide clips of a pack against each other and against the camera data. No Blender.

python3 guide_check.py packs/S010 [--json check.json]

sync    guide, depth and mask clips have the frames and rate that guide.json and shot.json declare
mask    two values only, and the box of the white area sits where the camera data projects the
        subject; every sampled frame is checked (the first-frame mask PNG only speaks for itself)
crop    the mask touches the edge of the frame if, and only if, the projected subject leaves it
depth   inside the subject there is usable range: not all white, not all black

Tolerances are wide enough for the differences between Blender versions: the projection uses the
corners of the 3D bounding box, which is never smaller than the real silhouette.
Exit code: 0 pass, 1 fail.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json  # noqa: E402

import manifest  # noqa: E402
import timing  # noqa: E402
import videoio  # noqa: E402

GRID = 160  # long edge of the measuring grid, pixels
CENTRE_TOL = 0.05  # of the frame, between projected and measured centre
GROW_TOL = 0.03  # of the frame, how far the mask may stick out of the projected box
BINARY_MIN = 0.90  # share of pixels close to black or white (edges are anti-aliased)
DEPTH_RANGE = (20, 250)  # grey levels: the subject's mean must be between them
SAMPLES = 7


def box(img, w, h, level=128):
    """(x0, y0, x1, y1) of the white area as fractions, or None when there is none."""
    rows = [y for y in range(h) if max(img[y * w : (y + 1) * w]) >= level]
    if not rows:
        return None
    cols = [x for x in range(w) if max(img[x::w]) >= level]
    return cols[0] / w, rows[0] / h, (cols[-1] + 1) / w, (rows[-1] + 1) / h


def check_sync(guide, plan, clips):
    errs, n = [], guide["frames"][1] - guide["frames"][0] + 1
    want = timing.parse_fps(guide.get("fps_ratio") or guide["fps"])
    for name, v in clips.items():
        if v["frames"] != n:
            errs.append(f"{name}: {v['frames']} frames, guide.json says {n}")
        if timing.parse_fps(v["fps"]) != want:
            errs.append(f"{name}: {v['fps']} fps, guide.json says {timing.fps_str(want)}")
        if [v["width"], v["height"]] != guide["resolution"]:
            errs.append(
                f"{name}: {v['width']}x{v['height']}, guide.json says {guide['resolution']}"
            )
    if plan["timing"]["frame_count"] not in (None, n):
        errs.append(f"shot.json says {plan['timing']['frame_count']} frames, guide.json {n}")
    return errs


def check_mask(img, w, h, point, frame):
    errs = []
    sharp = sum(1 for v in img if v < 40 or v > 215) / len(img)
    if sharp < BINARY_MIN:
        errs.append(f"mask frame {frame}: only {sharp:.0%} of it is black or white")
    seen = box(img, w, h)
    if not point.get("inside", True) and seen is None:
        return errs
    if seen is None:
        return errs + [f"mask frame {frame}: the subject is missing"]
    px0, px1 = point["x"] - point["w"] / 2, point["x"] + point["w"] / 2
    py0, py1 = point["y"] - point["h"] / 2, point["y"] + point["h"] / 2
    edge = 1.5 / min(w, h)
    touches = seen[0] < edge or seen[1] < edge or seen[2] > 1 - edge or seen[3] > 1 - edge
    if touches and not point["cropped"]:
        errs.append(f"mask frame {frame}: cut by the frame, but the camera data has it inside")
    if point["cropped"]:
        return errs  # the box is clipped: its centre says nothing
    cx, cy = (seen[0] + seen[2]) / 2, (seen[1] + seen[3]) / 2
    if abs(cx - point["x"]) > CENTRE_TOL or abs(cy - point["y"]) > CENTRE_TOL:
        errs.append(
            f"mask frame {frame}: centre ({cx:.3f}, {cy:.3f}), camera data says "
            f"({point['x']:.3f}, {point['y']:.3f})"
        )
    g = GROW_TOL
    if seen[0] < px0 - g or seen[2] > px1 + g or seen[1] < py0 - g or seen[3] > py1 + g:
        errs.append(f"mask frame {frame}: it sticks out of the projected subject box")
    return errs


def check_depth(depth, mask, frame):
    inside = [d for d, m in zip(depth, mask, strict=True) if m > 215]
    if not inside:
        return []
    mean = sum(inside) / len(inside)
    lo, hi = DEPTH_RANGE
    if not lo <= mean <= hi:
        return [f"depth frame {frame}: subject mean {mean:.0f}, outside {lo}-{hi}: range is wasted"]
    return []


def run(folder):
    guide = json.load(open(os.path.join(folder, "guide.json"), encoding="utf-8"))
    plan = manifest.read(folder)
    files = {k: v for k, v in guide["files"].items() if v.endswith(".mp4")}
    paths = {k: os.path.join(folder, v) for k, v in files.items()}
    clips = {k: videoio.probe(p) for k, p in paths.items()}
    errs, notes = check_sync(guide, plan, clips), []
    track = {p["frame"]: p for p in plan["approved"]["framing"]["track"]}
    if "mask_clip" not in paths:
        return errs, ["no mask clip: subject, crop and depth were not checked"]
    if not track:
        notes.append("no subject track in this pack: mask position and crop were not checked")
    rw, rh = guide["resolution"]
    w, h = (GRID, round(GRID * rh / rw)) if rw >= rh else (round(GRID * rw / rh), GRID)
    masks = videoio.grey(paths["mask_clip"], w, h)
    depths = videoio.grey(paths["depth"], w, h) if "depth" in paths else None
    step = max(1, (len(masks) - 1) // (SAMPLES - 1))
    for f in range(0, len(masks), step):
        if f in track:
            errs += check_mask(masks[f], w, h, track[f], f)
        if depths and f < len(depths):
            errs += check_depth(depths[f], masks[f], f)
    return errs, notes


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pack")
    ap.add_argument("--json")
    a = ap.parse_args()
    errs, notes = run(a.pack)
    for x in notes:
        print(f"[note] {x}")
    for x in errs:
        print(f"[FAIL] {x}")
    if a.json:
        manifest.write_json(a.json, {"schema": "bcf.guide-check/1", "errors": errs, "notes": notes})
    print("guide: FAIL" if errs else "guide: OK")
    return 1 if errs else 0


if __name__ == "__main__":
    import clierr

    sys.exit(clierr.run(main, __file__))
