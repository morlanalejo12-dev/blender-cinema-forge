#!/usr/bin/env python3
"""Reference before geometry: what the shot should feel like, measured. Pure Python + ffmpeg.

python3 reference.py --out projects/puerto/ref --ref frame1.jpg frame2.png [--north "night docks, rain"]

Copies the images into --out, measures them (value range, palette, warmth, saturation) and
writes reference.json, a contact sheet of the references and the looks that fit them.
A written north alone is valid: then there is no palette to match, only words to steer the looks.
References stay local (they are often someone else's frames): never commit or upload them.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil

import contact_sheet
import imgstats
import lookdev


def merge_palettes(palettes: list[list[dict]], k: int = 6) -> list[dict]:
    """One palette for several images: equal weight per image, the k heaviest colours,
    near-duplicates (Delta E < 8) folded together."""
    entries = [dict(e, weight=e["weight"] / len(palettes)) for pal in palettes for e in pal]
    entries.sort(key=lambda e: -e["weight"])
    out: list[dict] = []
    for e in entries:
        near = next((o for o in out if imgstats.delta_e(o["lab"], e["lab"]) < 8), None)
        if near:
            near["weight"] += e["weight"]
        else:
            out.append(dict(e))
    out = sorted(out, key=lambda e: -e["weight"])[:k]
    total = sum(e["weight"] for e in out) or 1
    for e in out:
        e["weight"] = round(e["weight"] / total, 4)
    return out


def average(dicts: list[dict]) -> dict:
    keys = dicts[0].keys()
    return {k: round(sum(d[k] for d in dicts) / len(dicts), 4) for k in keys}


def analyse(images: list[str]) -> dict:
    stats = [imgstats.measure(p) for p in images]
    hist = [round(sum(s["histogram"][i] for s in stats) / len(stats), 4) for i in range(16)]
    return {
        "images": [os.path.basename(p) for p in images],
        "value": average([s["value"] for s in stats]),
        "colour": average([s["colour"] for s in stats]),
        "palette": merge_palettes([s["palette"] for s in stats]),
        "histogram": hist,
    }


def build(out: str, refs: list[str], north: str = "") -> dict:
    if not refs and not north.strip():
        raise ValueError("give at least one --ref image or a --north sentence")
    os.makedirs(out, exist_ok=True)
    local = []
    for i, r in enumerate(refs, 1):
        if not os.path.exists(r):
            raise FileNotFoundError(r)
        dst = os.path.join(out, f"ref_{i:02d}{os.path.splitext(r)[1].lower()}")
        if os.path.abspath(r) != os.path.abspath(dst):
            shutil.copyfile(r, dst)
        local.append(dst)
    data = analyse(local) if local else {"images": []}
    data["north"] = north
    data["looks"] = lookdev.suggest(north, data if local else None, 4)
    if local:
        data["sheet"] = contact_sheet.build(
            local, os.path.join(out, "reference_sheet.jpg"), cols=min(3, len(local))
        )["sheet"]
    with open(os.path.join(out, "reference.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out, ".gitignore"), "w", encoding="utf-8") as f:
        f.write("# references are often other people's frames: keep them local\nref_*\n")
    return data


def summary(data: dict) -> list[str]:
    out = []
    if data.get("images"):
        v, c = data["value"], data["colour"]
        tone = "dark" if v["mean"] < 0.25 else "bright" if v["mean"] > 0.55 else "mid"
        temp = "warm" if c["warmth"] > 0.04 else "cool" if c["warmth"] < -0.03 else "neutral"
        out.append(
            f"reference: {len(data['images'])} image(s), {tone} (mean {v['mean']:.2f}), "
            f"contrast {v['contrast']:.2f}, {temp}, saturation {c['saturation']:.2f}"
        )
        out.append("palette: " + " ".join(p["hex"] for p in data["palette"]))
    if data.get("north"):
        out.append(f"north: {data['north']}")
    out.append("looks to try: " + ", ".join(f"{s['name']} ({s['why']})" for s in data["looks"]))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--ref", nargs="*", default=[])
    ap.add_argument("--north", default="")
    a = ap.parse_args()
    data = build(a.out, a.ref, a.north)
    print("\n".join(summary(data)))
    print(f"wrote {os.path.join(a.out, 'reference.json')}")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
