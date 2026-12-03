#!/usr/bin/env python3
"""Image measurements in plain Python: ffmpeg decodes, nothing else is needed (no numpy, no PIL).

python3 imgstats.py render.png [--mask mask.png]        # prints the measurements as JSON

Every image is read downscaled (96 px wide by default): enough for value, palette and
composition, cheap enough to run on every variant. Values are sRGB-encoded 0..1 as displayed.
Used by reference.py, critic.py and director.py.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess

WIDTH = 96


class Image:
    def __init__(self, w: int, h: int, px: list[tuple[float, float, float]]):
        self.w, self.h, self.px = w, h, px

    def at(self, x: int, y: int):
        return self.px[y * self.w + x]


def load(path: str, width: int = WIDTH, height: int | None = None) -> Image:
    """Decode the first frame of any image or video ffmpeg reads, as an RGB grid."""
    scale = f"scale={width}:{height if height else -2}:flags=area"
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
            f"{scale},format=rgb24",
            "-f",
            "rawvideo",
            "-",
        ],
        capture_output=True,
        check=True,
    ).stdout
    h = len(raw) // (3 * width)
    if h == 0:
        raise ValueError(f"{path}: ffmpeg decoded no pixels")
    px = [(raw[i] / 255, raw[i + 1] / 255, raw[i + 2] / 255) for i in range(0, 3 * width * h, 3)]
    return Image(width, h, px)


# ---------------------------------------------------------------- colour


def luma(p) -> float:
    """Rec.709 luma of display-encoded RGB, 0..1: what the eye reads as value."""
    return 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]


def saturation(p) -> float:
    hi, lo = max(p), min(p)
    return 0.0 if hi <= 1e-6 else (hi - lo) / hi


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lab(p) -> tuple[float, float, float]:
    """sRGB (0..1) to CIE Lab, D65."""
    r, g, b = (_lin(c) for c in p)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(a, b) -> float:
    return math.dist(a, b)


def hex_color(p) -> str:
    return "#" + "".join(f"{round(max(0.0, min(1.0, c)) * 255):02x}" for c in p)


def rgb_from_hex(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))


# ---------------------------------------------------------------- statistics


def percentile(values: list[float], q: float) -> float:
    s = sorted(values)
    if not s:
        return 0.0
    k = (len(s) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def values(img: Image, mask: list[bool] | None = None, inside: bool = True) -> list[float]:
    return [luma(p) for i, p in enumerate(img.px) if mask is None or mask[i] == inside]


def value_stats(img: Image) -> dict:
    v = values(img)
    p5, p50, p95 = (percentile(v, q) for q in (0.05, 0.5, 0.95))
    return {
        "mean": round(sum(v) / len(v), 4),
        "p5": round(p5, 4),
        "p50": round(p50, 4),
        "p95": round(p95, 4),
        "contrast": round(p95 - p5, 4),
        "crushed": round(sum(x < 0.03 for x in v) / len(v), 4),
        "clipped": round(sum(x > 0.97 for x in v) / len(v), 4),
    }


def histogram(v: list[float], bins: int = 16) -> list[float]:
    h = [0] * bins
    for x in v:
        h[min(bins - 1, int(x * bins))] += 1
    n = max(1, len(v))
    return [c / n for c in h]


def hist_distance(a: list[float], b: list[float]) -> float:
    """0 = same value distribution, 1 = no overlap."""
    return sum(abs(x - y) for x, y in zip(a, b, strict=True)) / 2


def palette(img: Image, k: int = 5, iterations: int = 12) -> list[dict]:
    """Dominant colours by k-means in Lab. Deterministic: seeds are luma quantiles."""
    pts = [lab(p) for p in img.px]
    order = sorted(range(len(pts)), key=lambda i: pts[i][0])
    centers = [pts[order[int((j + 0.5) * len(order) / k)]] for j in range(k)]
    assign = [0] * len(pts)
    for _ in range(iterations):
        for i, p in enumerate(pts):
            assign[i] = min(range(k), key=lambda c: delta_e(p, centers[c]))
        for c in range(k):
            members = [pts[i] for i in range(len(pts)) if assign[i] == c]
            if members:
                centers[c] = tuple(sum(m[d] for m in members) / len(members) for d in range(3))
    out = []
    for c in range(k):
        idx = [i for i in range(len(pts)) if assign[i] == c]
        if not idx:
            continue
        rgb = tuple(sum(img.px[i][d] for i in idx) / len(idx) for d in range(3))
        out.append(
            {
                "hex": hex_color(rgb),
                "lab": [round(x, 2) for x in centers[c]],
                "weight": len(idx) / len(pts),
            }
        )
    out.sort(key=lambda e: -e["weight"])
    for e in out:
        e["weight"] = round(e["weight"], 4)
    return out


def palette_spread(pal: list[dict]) -> float:
    """Weighted mean Lab distance between palette colours: how much the colours differ."""
    tot = wsum = 0.0
    for i, a in enumerate(pal):
        for b in pal[i + 1 :]:
            w = a["weight"] * b["weight"]
            tot += w * delta_e(a["lab"], b["lab"])
            wsum += w
    return round(tot / wsum, 2) if wsum else 0.0


def palette_distance(a: list[dict], b: list[dict]) -> float:
    """Symmetric weighted nearest-colour Lab distance (Delta E). Under ~10 reads as the same palette."""

    def one_way(x, y):
        return sum(e["weight"] * min(delta_e(e["lab"], f["lab"]) for f in y) for e in x) / max(
            1e-9, sum(e["weight"] for e in x)
        )

    return round((one_way(a, b) + one_way(b, a)) / 2, 2)


def colour_stats(img: Image) -> dict:
    n = len(img.px)
    sat = [saturation(p) for p in img.px]
    warm = sum(p[0] - p[2] for p in img.px) / n
    return {
        "saturation": round(sum(sat) / n, 4),
        "saturation_p90": round(percentile(sat, 0.9), 4),
        "warmth": round(warm, 4),  # > 0 warm (red over blue), < 0 cool
    }


# ---------------------------------------------------------------- mask and composition


def mask_bits(img: Image) -> list[bool]:
    return [luma(p) > 0.5 for p in img.px]


def dilate(bits: list[bool], w: int, h: int, r: int) -> list[bool]:
    out = bits[:]
    for y in range(h):
        for x in range(w):
            if bits[y * w + x]:
                continue
            out[y * w + x] = any(
                bits[yy * w + xx]
                for yy in range(max(0, y - r), min(h, y + r + 1))
                for xx in range(max(0, x - r), min(w, x + r + 1))
            )
    return out


def mask_stats(img: Image, mask: Image) -> dict:
    """Subject placement and silhouette from a white-on-black mask of the same frame."""
    if (mask.w, mask.h) != (img.w, img.h):
        raise ValueError("the mask and the image must have the same aspect")
    bits = mask_bits(mask)
    w, h = img.w, img.h
    cover = sum(bits) / len(bits)
    if not any(bits):
        return {"coverage": 0.0}
    xs = [i % w for i, b in enumerate(bits) if b]
    ys = [i // w for i, b in enumerate(bits) if b]
    cx, cy = (sum(xs) / len(xs) + 0.5) / w, (sum(ys) / len(ys) + 0.5) / h
    ring_bits = dilate(bits, w, h, max(2, w // 24))
    ring = [ring_bits[i] and not bits[i] for i in range(len(bits))]
    inside = values(img, bits)
    around = [luma(img.px[i]) for i, b in enumerate(ring) if b] or [0.0]
    lab_in = [lab(img.px[i]) for i, b in enumerate(bits) if b]
    lab_ring = [lab(img.px[i]) for i, b in enumerate(ring) if b] or [(0, 0, 0)]
    mean_in = tuple(sum(c[d] for c in lab_in) / len(lab_in) for d in range(3))
    mean_ring = tuple(sum(c[d] for c in lab_ring) / len(lab_ring) for d in range(3))
    return {
        "coverage": round(cover, 4),
        "centroid": [round(cx, 4), round(cy, 4)],
        "bbox": [
            round(min(xs) / w, 4),
            round(min(ys) / h, 4),
            round((max(xs) + 1) / w, 4),
            round((max(ys) + 1) / h, 4),
        ],
        # distance to the nearest thirds line (on a line counts, not only the crossings)
        "thirds_distance": round(min(min(abs(cx - t), abs(cy - t)) for t in (1 / 3, 2 / 3)), 4),
        "center_distance": round(math.dist((cx, cy), (0.5, 0.5)), 4),
        "silhouette_value": round(abs(sum(inside) / len(inside) - sum(around) / len(around)), 4),
        "silhouette_delta_e": round(delta_e(mean_in, mean_ring), 2),
    }


def measure(path: str, mask_path: str | None = None, width: int = WIDTH) -> dict:
    img = load(path, width)
    out = {
        "file": path,
        "size": [img.w, img.h],
        "value": value_stats(img),
        "colour": colour_stats(img),
        "palette": palette(img),
        "histogram": [round(x, 4) for x in histogram(values(img))],
    }
    out["palette_spread"] = palette_spread(out["palette"])
    if mask_path:
        out["subject"] = mask_stats(img, load(mask_path, img.w, img.h))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("image")
    ap.add_argument("--mask")
    ap.add_argument("--width", type=int, default=WIDTH)
    a = ap.parse_args()
    print(json.dumps(measure(a.image, a.mask, a.width), indent=2))


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
