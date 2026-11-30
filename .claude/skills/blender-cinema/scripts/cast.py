#!/usr/bin/env python3
"""Cast plan for a colour-ID previz: who is who, which colour, which numbered reference image.

python3 cast.py cast.json --out plan.json [--previz previz.mp4] [--aspect 9:16]

The method: in the Blender previz every character and prop is one flat ID colour; the environment
stays neutral. Reference images are numbered (environment first, then the cast with an image). The
video model gets the previz as the motion reference and the numbered images as the look, and the
prompt maps each colour to its image. Cast without an image ("ref": false) is described in text.

cast.json:
{"title": "...", "aspect": "9:16",
 "environment": {"label": "night car meet on a wet street", "describe": "...", "refs": 2},
 "cast": [{"id": "woman", "label": "the woman", "prefix": "SUBJECT", "kind": "character",
           "describe": "about 25, fitted red dress, long dark hair", "ref": true}, ...]}
kind: character | prop | object. prefix: Blender object-name prefix the colour goes on.
color (optional): one of the palette names; pick one the scene's own lights do not use.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

# ID colours, sRGB hex, in order of use: far apart in hue, none of them grey
PALETTE = [
    ("red", "#E53935"),
    ("yellow", "#FDD835"),
    ("blue", "#3F7BE0"),
    ("magenta", "#D63FC7"),
    ("orange", "#F2922B"),
    ("green", "#43B54C"),
    ("cyan", "#2EC4C4"),
    ("purple", "#8E4FD6"),
]
MAX_IMAGES = 30  # Seedance 2.5 reference-to-video image_urls limit (docs.higgsfield.ai, 2026-11-30)
SHEET = {
    "character": (
        "Character reference sheet of {label}: {describe}. Three views side by side on a plain "
        "neutral grey studio background: full body front, full body back, and a close-up of the "
        "face. Even soft studio light, photoreal, sharp, no text, no logos."
    ),
    "prop": (
        "Reference sheet of {label}: {describe}. Three views on a plain neutral grey studio "
        "background: side, three-quarter and a detail close-up. Even soft light, photoreal, "
        "no text, no logos, no readable plates."
    ),
    "object": (
        "Reference sheet of {label}: {describe}. Three angles on a plain neutral grey background, "
        "even soft light, photoreal, no text."
    ),
}
ENV = (
    "Photoreal wide establishing photo of {label}: {describe}. Empty of people and of the main "
    "cast, cinematic light, high detail. Variation {n} of {total}: {angle}."
)
ANGLES = ["eye-level wide view", "low angle from the opposite side", "high angle overview"]


def srgb_to_linear(hex_color):
    def ch(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    h = hex_color.lstrip("#")
    return [round(ch(h[i : i + 2]), 5) for i in (0, 2, 4)]


def plan(data):
    """Assign colours and image numbers; return the full plan."""
    cast = data.get("cast") or []
    if not cast:
        sys.exit("cast.json: empty cast")
    if len(cast) > len(PALETTE):
        sys.exit(f"cast.json: {len(cast)} cast members, the palette has {len(PALETTE)} colours")
    ids = [c["id"] for c in cast]
    if len(set(ids)) != len(ids):
        sys.exit("cast.json: duplicate ids")
    env = data.get("environment") or {}
    n_env = int(env.get("refs", 1))
    images, members = [], []
    for k in range(n_env):
        images.append(
            {
                "n": len(images) + 1,
                "for": "environment",
                "file": f"refs/img{len(images) + 1:02d}_environment.png",
                "prompt": ENV.format(
                    label=env.get("label", "the location"),
                    describe=env.get("describe", ""),
                    n=k + 1,
                    total=n_env,
                    angle=ANGLES[k % len(ANGLES)],
                ),
            }
        )
    named = dict(PALETTE)
    asked = [c["color"] for c in cast if c.get("color")]
    if any(x not in named for x in asked) or len(set(asked)) != len(asked):
        sys.exit(f"cast.json: colours must be distinct names from {', '.join(named)}")
    free = [n for n, _ in PALETTE if n not in asked]
    for c in cast:
        name = c.get("color") or free.pop(0)
        hx = named[name]
        m = dict(c, color=name, hex=hx, linear=srgb_to_linear(hx), image=None)
        m.setdefault("kind", "character")
        m.setdefault("ref", True)
        m.setdefault("describe", "")
        if m["kind"] not in SHEET:
            sys.exit(f"cast {m['id']}: kind must be one of {', '.join(SHEET)}")
        if m["ref"]:
            m["image"] = len(images) + 1
            images.append(
                {
                    "n": m["image"],
                    "for": m["id"],
                    "file": f"refs/img{m['image']:02d}_{m['id']}.png",
                    "prompt": SHEET[m["kind"]].format(label=m["label"], describe=m["describe"]),
                }
            )
        members.append(m)
    if len(images) > MAX_IMAGES:
        sys.exit(f"{len(images)} reference images; Seedance 2.5 takes {MAX_IMAGES}")
    return {
        "title": data.get("title", ""),
        "aspect": data.get("aspect", "16:9"),
        "environment": dict(env, images=list(range(1, n_env + 1))),
        "cast": members,
        "images": images,
    }


def video_prompt(p, extra=""):
    """Seedance prompt: the colour key in words."""
    env = p["environment"]
    nums = env["images"]
    rng = f"image {nums[0]}" if len(nums) == 1 else f"images {nums[0]}-{nums[-1]}"
    lines = [
        "Follow the reference video exactly for the camera, the cuts, the timing and where every "
        "figure stands and moves. The flat colours in the reference video are only an ID key: "
        "no flat colour appears in the result.",
        f"The setting is {env.get('label', 'the location')}, as in {rng}.",
    ]
    for m in p["cast"]:
        who = f"The {m['color']} {'figure' if m['kind'] == 'character' else 'shape'}"
        if m["image"]:
            lines.append(f"{who} is {m['label']} from image {m['image']}.")
        else:
            lines.append(f"{who} is {m['label']}: {m['describe']}.")
    lines.append("Photoreal, natural motion, no morphing, keep every identity consistent.")
    if extra:
        lines.append(extra)
    return " ".join(lines)


def seedance(p, seconds, extra=""):
    return {
        "_endpoint": "bytedance/seedance-2.5/reference-to-video",
        "_source": "https://docs.higgsfield.ai/docs/models/seedance-2-5/reference-to-video",
        "_verified_at": "2026-11-30",
        "_note": "video_urls: the previz clip; image_urls: the numbered references, in order",
        "video_urls": ["<public URL of previz.mp4>"],
        "image_urls": [f"<public URL of {im['file']}>" for im in p["images"]],
        "prompt": video_prompt(p, extra),
        "duration": min(30, max(4, math.ceil(seconds))),
        "aspect_ratio": p["aspect"]
        if p["aspect"] in ("16:9", "4:3", "1:1", "3:4", "9:16", "21:9")
        else "16:9",
        "resolution": "1080p",
        "generate_audio": False,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cast")
    ap.add_argument("--out", required=True, help="plan.json (colours, image numbers, prompts)")
    ap.add_argument("--seconds", type=float, help="previz length: also writes seedance.json")
    ap.add_argument("--extra", default="", help="one more sentence for the video prompt")
    a = ap.parse_args()
    p = plan(json.load(open(a.cast, encoding="utf-8")))
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(p, open(out, "w", encoding="utf-8"), indent=2)
    print(f"plan: {out}")
    for m in p["cast"]:
        ref = f"image {m['image']}" if m["image"] else "prompt only"
        print(f"  {m['color']:8} {m['hex']}  {m['label']}  ({m['prefix']}*)  -> {ref}")
    print(f"  {len(p['images'])} reference image(s): " + ", ".join(i["file"] for i in p["images"]))
    if a.seconds:
        sd = os.path.join(os.path.dirname(out), "seedance.json")
        json.dump(seedance(p, a.seconds, a.extra), open(sd, "w", encoding="utf-8"), indent=2)
        print(f"seedance: {sd}")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
