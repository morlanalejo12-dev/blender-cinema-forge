#!/usr/bin/env python3
"""The critic: is this render generic, and does it look like the reference? Pure Python + ffmpeg.

python3 critic.py render.png [--mask mask.png] [--reference ref/reference.json] [--json out.json]

Six measurements, each 0 (has intent) .. 1 (generic), weighted into one `generic` score:
  value      flat tonal range (p95 - p5 of luma)                     weight 0.15
  midtones   most of the frame stuck in the middle greys              weight 0.15
  separation the subject does not stand out from what surrounds it    weight 0.20  (needs --mask)
  modelling  the subject is lit flat: no light-to-shadow across it    weight 0.20  (needs --mask)
  colour     no colour idea: low saturation and no hue contrast       weight 0.20
  placement  dead centre at a medium size, the default framing        weight 0.10  (needs --mask)
Without a mask, the mask terms are left out and the weights renormalised.
With --reference, `ref_match` (0..1) compares palette (Delta E), value histogram and warmth.
Every term over its threshold prints one concrete fix, never an adjective.
verdict: pass when generic <= 0.45 and, with a reference, ref_match >= 0.5.
The score informs a person's choice; it does not replace it.
"""

from __future__ import annotations

import argparse
import json

import imgstats

WEIGHTS = {
    "value": 0.15,
    "midtones": 0.15,
    "separation": 0.20,
    "modelling": 0.20,
    "colour": 0.20,
    "placement": 0.10,
}
MASK_TERMS = {"separation", "modelling", "placement"}
GENERIC_MAX = 0.45
REF_MIN = 0.5
FLAG = 0.6  # a term at or over this gets a note

FIX = {
    "value": "tonal range {v:.2f} (want > 0.55): darken the background or raise the key/fill ratio "
    "(looks: low_key_rim, sodium_night)",
    "midtones": "{v:.0%} of the frame is middle grey: push the background darker or lighter than "
    "the subject, add a pool of light or a deep shadow",
    "separation": "the subject differs from its surroundings by only {v:.2f} in value: add a rim, "
    "change the background value, or move the subject against a darker/lighter area",
    "modelling": "light across the subject spans only {v:.2f}: move the key to the side "
    "(azimuth 60-90) and cut the fill, so the form turns from light to shadow",
    "colour": "no colour idea (saturation p90 {v:.2f}): give the key and the rim different "
    "temperatures, or pick a look with a colour split (golden_hour, blue_hour, neon_split)",
    "placement": "subject centred at a medium size: try a third (camera shift) or a bolder scale "
    "in the blockout",
}


def clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def hue_spread(pal: list[dict]) -> float:
    """Weighted chroma distance (a*, b* only) between palette colours: hue contrast."""
    tot = wsum = 0.0
    for i, a in enumerate(pal):
        for b in pal[i + 1 :]:
            w = a["weight"] * b["weight"]
            tot += w * ((a["lab"][1] - b["lab"][1]) ** 2 + (a["lab"][2] - b["lab"][2]) ** 2) ** 0.5
            wsum += w
    return tot / wsum if wsum else 0.0


def terms(img: imgstats.Image, mask: imgstats.Image | None) -> tuple[dict, dict]:
    """(generic term 0..1, raw value shown in the fix) per measurement."""
    vals = imgstats.values(img)
    vs = imgstats.value_stats(img)
    col = imgstats.colour_stats(img)
    pal = imgstats.palette(img)
    mid = sum(0.3 <= v <= 0.7 for v in vals) / len(vals)
    hs = hue_spread(pal)
    t = {
        "value": 1 - clamp((vs["contrast"] - 0.3) / 0.4),
        "midtones": clamp((mid - 0.4) / 0.5),
        "colour": 1 - clamp(max(hs / 25, (col["saturation_p90"] - 0.1) / 0.4)),
    }
    raw = {"value": vs["contrast"], "midtones": mid, "colour": col["saturation_p90"]}
    if mask is not None:
        ms = imgstats.mask_stats(img, mask)
        if ms["coverage"] > 0.001:
            bits = imgstats.mask_bits(mask)
            inside = imgstats.values(img, bits)
            spread = imgstats.percentile(inside, 0.95) - imgstats.percentile(inside, 0.05)
            sep = max(ms["silhouette_value"], ms["silhouette_delta_e"] / 100)
            centred = 1 - clamp((ms["center_distance"] - 0.05) / 0.15)
            medium = 1 - clamp(abs(ms["coverage"] - 0.12) / 0.2)
            t["separation"] = 1 - clamp(sep / 0.3)
            t["modelling"] = 1 - clamp((spread - 0.1) / 0.35)
            t["placement"] = centred * medium
            raw.update(separation=sep, modelling=spread, placement=ms["center_distance"])
            raw["_subject"] = ms
    return t, raw


def generic_score(t: dict) -> float:
    w = {k: WEIGHTS[k] for k in t}
    return round(sum(t[k] * w[k] for k in t) / sum(w.values()), 3)


def ref_match(stats: dict, ref: dict) -> float:
    """1 = same palette, value distribution and warmth as the reference."""
    pd = imgstats.palette_distance(stats["palette"], ref["palette"])
    hd = imgstats.hist_distance(stats["histogram"], ref["histogram"])
    wd = abs(stats["colour"]["warmth"] - ref["colour"]["warmth"])
    score = 1 - (0.45 * clamp(pd / 40) + 0.35 * hd + 0.2 * clamp(wd / 0.25))
    return round(clamp(score), 3)


def ref_notes(stats: dict, ref: dict) -> list[str]:
    out = []
    dv = stats["value"]["mean"] - ref["value"]["mean"]
    if abs(dv) > 0.08:
        out.append(
            f"overall {'brighter' if dv > 0 else 'darker'} than the reference by {abs(dv):.2f}: "
            f"{'lower' if dv > 0 else 'raise'} the lights or the world strength"
        )
    dw = stats["colour"]["warmth"] - ref["colour"]["warmth"]
    if abs(dw) > 0.05:
        out.append(
            f"{'warmer' if dw > 0 else 'cooler'} than the reference: move the key toward "
            f"{'higher' if dw > 0 else 'lower'} kelvin"
        )
    dc = stats["value"]["contrast"] - ref["value"]["contrast"]
    if abs(dc) > 0.15:
        out.append(
            f"{'more' if dc > 0 else 'less'} contrast than the reference ({stats['value']['contrast']:.2f} "
            f"vs {ref['value']['contrast']:.2f}): {'add fill' if dc > 0 else 'cut the fill'}"
        )
    return out


def critique(
    image: str,
    mask: str | None = None,
    reference: dict | None = None,
    composition_only: bool = False,
) -> dict:
    """composition_only: blockout stage, grey clay; colour and value are not judged yet."""
    img = imgstats.load(image)
    m = imgstats.load(mask, img.w, img.h) if mask else None
    t, raw = terms(img, m)
    if composition_only:
        t = {k: v for k, v in t.items() if k in {"separation", "placement"}}
    stats = {
        "value": imgstats.value_stats(img),
        "colour": imgstats.colour_stats(img),
        "palette": imgstats.palette(img),
        "histogram": imgstats.histogram(imgstats.values(img)),
    }
    out = {
        "image": image,
        "generic": generic_score(t) if t else None,
        "terms": {k: round(v, 3) for k, v in t.items()},
        "notes": [
            FIX[k].format(v=raw[k])
            for k, v in sorted(t.items(), key=lambda kv: -kv[1])
            if v >= FLAG
        ],
        "value": stats["value"],
        "colour": stats["colour"],
        "palette": [p["hex"] for p in stats["palette"]],
    }
    if "_subject" in raw:
        out["subject"] = raw["_subject"]
        cov = raw["_subject"]["coverage"]
        bb = raw["_subject"]["bbox"]
        if cov < 0.02:
            out["notes"].append(
                f"the subject fills only {cov:.1%} of the frame: get closer or use a longer lens"
            )
        if min(bb[0], bb[1]) <= 0.0 or max(bb[2], bb[3]) >= 1.0:
            out["notes"].append("the subject touches the frame edge: pull back or reframe")
    if reference and not composition_only:
        out["ref_match"] = ref_match(stats, reference)
        out["notes"] += ref_notes(stats, reference)
    ok = out["generic"] is None or out["generic"] <= GENERIC_MAX
    if "ref_match" in out:
        ok = ok and out["ref_match"] >= REF_MIN
    out["verdict"] = "pass" if ok else "revise"
    return out


def line(c: dict) -> str:
    parts = []
    if c.get("generic") is not None:
        parts.append(f"generic {c['generic']:.2f}")
    if "ref_match" in c:
        parts.append(f"ref match {c['ref_match']:.2f}")
    parts.append(c["verdict"])
    return ", ".join(parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("image")
    ap.add_argument("--mask")
    ap.add_argument("--reference", help="reference.json from reference.py")
    ap.add_argument("--composition-only", action="store_true", help="blockout: judge framing only")
    ap.add_argument("--json", help="write the full critique here")
    a = ap.parse_args()
    ref = json.load(open(a.reference, encoding="utf-8")) if a.reference else None
    c = critique(a.image, a.mask, ref, a.composition_only)
    print(f"{a.image}: {line(c)}")
    for k, v in c["terms"].items():
        print(f"  {k:<10} {v:.2f}")
    for n in c["notes"]:
        print(f"  - {n}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(c, f, indent=2)


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
