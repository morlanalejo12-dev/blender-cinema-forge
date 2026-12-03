#!/usr/bin/env python3
"""Local demo of compare.py with videos whose truth is known. No network, account or Blender.

python3 demo_compare.py --out demo

Draws an approved two-shot piece (96 frames, 24 fps, cut planned at frame 48) and three "final"
videos: one equal, one with the cut 8 frames late and the subject moved 10 % of the width, and
one that covers the subject. Compares each on its pixels, then checks what was measured against
the truth. Exit 1 if any measurement is off by more than 1 frame or 2 points of width.
"""

from __future__ import annotations

import argparse
import os
import random
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare  # noqa: E402
import manifest  # noqa: E402

W, H, FPS, N, CUT = 640, 360, 24, 96, 48
SUB = 72  # side of the subject, pixels
CASES = {  # cut frame, shift of the subject in fractions of the width, first frame that hides it
    "1_coincide": (48, 0.0, None),
    "2_desviado": (56, 0.10, None),
    "3_oculto": (48, 0.0, 10),
}
EXPECT = {"1_coincide": "pass", "2_desviado": "deviates", "3_oculto": "indeterminate"}


def noise_tile(seed, w, h, cell, lo, hi):
    """Rows of grey blocks; different seeds give different textures."""
    rnd, rows, row = random.Random(seed), [], b""
    for y in range(h):
        if y % cell == 0:
            vals = [rnd.randint(lo, hi) for _ in range(w // cell + 1)]
            row = bytes(v for x in range(w) for v in [vals[x // cell]] * 3)
        rows.append(row)
    return rows


def position(f, shot):
    """Agreed place of the subject: it drifts right in the first shot, holds in the second."""
    return (0.30 + 0.15 * f / CUT, 0.5) if shot == 0 else (0.60, 0.45)


def draw(cut, shift, hide_from):
    """All frames of one video as raw RGB."""
    back = [noise_tile(1, W, H, 40, 40, 90), noise_tile(2, W, H, 24, 120, 190)]
    subject = noise_tile(3, SUB, SUB, 12, 0, 255)
    cover = [bytes([128]) * (SUB * 2 * 3)] * (SUB * 2)
    for f in range(N):
        shot = 0 if f < cut else 1
        x, y = position(f, shot)
        img = bytearray(b"".join(back[shot]))
        tile, size = (
            (cover, SUB * 2) if hide_from is not None and f >= hide_from else (subject, SUB)
        )
        px, py = round((x + shift) * W - size / 2), round(y * H - size / 2)
        for r in range(size):
            at = ((py + r) * W + px) * 3
            img[at : at + size * 3] = tile[r]
        yield bytes(img)


def encode(path, frames):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}"]
    cmd += ["-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", path]
    subprocess.run(cmd, input=b"".join(frames), check=True)


def plan():
    track = []
    for f in range(N):
        x, y = position(f, 0 if f < CUT else 1)
        # the centre really drawn, in whole pixels
        x, y = (round(x * W - SUB / 2) + SUB / 2) / W, (round(y * H - SUB / 2) + SUB / 2) / H
        track.append({"frame": f, "x": x, "y": y, "w": SUB / W, "h": SUB / H, "inside": True})
    return {
        "schema": manifest.SCHEMA,
        "shot_id": "DEMO",
        "run_id": "synthetic-demo",
        "timing": {
            "fps": str(FPS),
            "frame_count": N,
            "interval": [0, N],
            "convention": manifest.CONVENTION,
            "blender_first": None,
        },
        "declared": {"source": "demo_compare.py: synthetic test images, not a generated video"},
        "scene": {"resolution": [W, H], "aspect": "16:9"},
        "approved": {
            "cuts": [CUT],
            "cut_tolerance_frames": 1,
            "framing": {"unit": "percent of the width", "tolerance_pct_width": 3.0, "track": track},
        },
        "references": ["aprobado.mp4"],
        "versions": manifest.tool_versions(),
        "files": [],
    }


def verdict(name, rep):
    """Differences between what was measured and the truth; empty when right."""
    cut, shift, hidden = CASES[name]
    c = {x["id"]: x for x in rep["checks"]}
    bad = []
    if rep["overall"] != EXPECT[name]:
        bad.append(f"overall {rep['overall']}, expected {EXPECT[name]}")
    seen = c["cut_1"]["observed"]
    if seen is None or abs(seen - cut) > 1:
        bad.append(f"cut measured at {seen}, truth {cut}")
    got = [r for r in c["framing"]["samples"] if "observed" in r]
    for r in got:
        if abs(r["dx_pct_width"] - shift * 100) > 2 or abs(r["dy_pct_width"]) > 2:
            bad.append(f"frame {r['frame']}: displacement {r['dx_pct_width']} %, truth {shift:.0%}")
    if hidden is None and not got:
        bad.append("the subject was never measured")
    if hidden is not None:
        if c["framing"]["status"] != "indeterminate":
            bad.append("hidden subject not marked indeterminate")
        bad += [
            f"frame {r['frame']}: measured although hidden" for r in got if r["frame"] >= hidden
        ]
        if c["cut_1"]["status"] != "pass":
            bad.append("the cut should still be measured")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="demo")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    def at(*p):
        return os.path.join(a.out, *p)

    encode(at("aprobado.mp4"), draw(CUT, 0.0, None))
    data = plan()
    size, sha = os.path.getsize(at("aprobado.mp4")), manifest.sha256(at("aprobado.mp4"))
    data["files"] = [{"path": "aprobado.mp4", "bytes": size, "sha256": sha}]
    manifest.write_json(at("shot.json"), data)
    failed = 0
    for name, case in CASES.items():
        encode(at(f"{name}.mp4"), draw(*case))
        rep = compare.run(at("shot.json"), at(f"{name}.mp4"), at(name), at("aprobado.mp4"))
        bad = verdict(name, rep)
        failed += bool(bad)
        print(f"\n== {name}.mp4")
        print(compare.summary(rep))
        print(f"  Informe: {os.path.abspath(at(name, 'report.html'))}")
        for b in bad:
            print(f"  ERROR DE MEDICIÓN: {b}")
    print(
        f"\n{len(CASES) - failed} de {len(CASES)} videos medidos dentro del margen "
        "(1 cuadro en el corte, 2 puntos del ancho en la posición)"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    import clierr

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(clierr.run(main, __file__))
