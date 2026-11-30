#!/usr/bin/env python3
"""One project file -> the whole hand-off: script, prompts, Cowork brief and a zip.

python3 kit.py project.json [--out DIR] [--zip]

Writes GUION.md (the script, in the project's language), PROMPTS.md (the reference-image prompts and
the Seedance 2.5 prompt, assembled in the blockout-to-Seedance structure), COWORK.md (a paste-ready
brief for Claude Cowork with the Higgsfield connector and approval stops) and, with --zip,
<slug>_kit.zip with those files, the blockout clip, its first frame and contact sheet, and the
.blend if present. One source, so the script, the prompts and the brief never drift apart.

project.json (see assets/project.schema.json):
{
  "title": "CALVING", "slug": "calving", "logline": "...", "seconds": 15, "aspect": "16:9",
  "cuts": false, "audio": true, "language": "es",
  "subject": "a lone sea kayaker beneath a towering glacier",
  "video_tag": "calving", "blockout": "previz/previz.mp4",
  "beats": [{"from": 0, "to": 3, "camera": "...", "action": "...", "camera_en": "..."}],
  "refs": [{"tag": "Kayaker", "file": "refs/kayaker.png", "aspect": "3:2",
            "kind": "character", "prompt": "...", "defines": "..."}],
  "colour_key": [{"colour": "blue", "what": "the defender", "tag": "CT"}],
  "action": "...", "performance": "...", "realism": "...", "sound": "..."
}
kind: character (a sheet of ONE person) | object | place.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import zipfile

SHEET_RULE = (
    "The character sheet shows different views and a face close-up of ONE person. Use the "
    "identity, proportions and wardrobe without reproducing the sheet's panels, labels or studio "
    "background. Show exactly one {who}."
)
REQUIRED = ("title", "slug", "seconds", "aspect", "video_tag", "beats", "refs", "subject")


def load(path):
    p = json.load(open(path, encoding="utf-8"))
    missing = [k for k in REQUIRED if k not in p]
    if missing:
        sys.exit(f"{path}: missing {', '.join(missing)}")
    if not 4 <= p["seconds"] <= 30:
        sys.exit("seconds must be 4-30 (Seedance 2.5 reference-to-video)")
    p.setdefault("blockout", "previz/previz.mp4")
    p.setdefault("cuts", False)
    p.setdefault("audio", True)
    p.setdefault("language", "en")
    return p


def video_prompt(p):
    """The Seedance prompt, in the blockout-to-Seedance structure: one paragraph per job."""
    tag = "@" + p["video_tag"]
    shot = (
        "Keep every cut where the reference cuts; within each shot, match its camera."
        if p["cuts"]
        else "Preserve its single continuous shot with no cuts."
    )
    paras = [
        f"Create photorealistic live-action footage of {p['subject']}, using {tag} as the camera, "
        "staging and action reference. Follow its camera path, framing progression, subject "
        f"positions, travel paths and timing as closely as possible. {shot} Replace the simple "
        "Blender shapes with real people, objects and places."
    ]
    if p.get("colour_key"):
        paras.append(
            "The flat colours in the reference video are only an identity key: no flat colour "
            "appears in the result. "
            + " ".join(
                f"The {c['colour']} shapes are {c['what']} from @{c['tag']}."
                for c in p["colour_key"]
            )
        )
    places = [r for r in p["refs"] if r.get("kind") == "place"]
    for r in p["refs"]:
        text = f"@{r['tag']} defines {r.get('defines', r.get('prompt', '')).rstrip('.')}."
        if r.get("kind") == "character":
            text += " " + SHEET_RULE.format(who=r.get("who", "person"))
        paras.append(text)
    if len(places) > 1:
        paras.append(
            "Use " + " and ".join("@" + r["tag"] for r in places) + " as appearance references for "
            "one location; adapt them to the layout and perspectives of the video. The video "
            "determines the geometry, positions, scale and camera composition."
        )
    if p.get("action"):
        paras.append(p["action"])
    moves = [b["camera_en"] for b in p["beats"] if b.get("camera_en")]
    moves = moves[:1] + [
        m if m.startswith(("the ", "a ", "an ")) else "the " + m for m in moves[1:]
    ]
    if moves:
        paras.append(
            "Follow the reference camera's "
            + ", ".join(moves[:-1])
            + (", and " if len(moves) > 1 else "")
            + moves[-1]
            + ". Match each movement's source timing, viewing direction, camera height, roll and "
            "subject size without adding flourishes."
        )
    paras.append(
        "Preserve the close passes and the foreground parallax; the subject is hidden wherever the "
        "reference hides it, then revealed as the camera continues. Keep the environment spatially "
        "consistent throughout."
    )
    for k in ("performance", "realism"):
        if p.get(k):
            paras.append(p[k])
    if p["audio"] and p.get("sound"):
        paras.append("Sound: " + p["sound"])
    return "\n\n".join(paras)


def guion(p):
    head = (
        "| Segundos | Cámara | Acción |"
        if p["language"] == "es"
        else "| Seconds | Camera | Action |"
    )
    rows = [f"| {b['from']:g}–{b['to']:g} | {b['camera']} | {b['action']} |" for b in p["beats"]]
    lines = [f"# {p['title']}", "", p.get("logline", ""), "",
             f"{p['seconds']:g} s · {p['aspect']} · " + ("cortes" if p["cuts"] else "un plano continuo"),
             "", head, "| --- | --- | --- |", *rows, ""]  # fmt: skip
    return "\n".join(lines)


def prompts(p):
    lines = [f"# {p['title']} — prompts", "",
             f"{p['seconds']:g} s · {p['aspect']} · Seedance 2.5 reference-to-video · audio "
             + ("on" if p["audio"] else "off"), "",
             "| Tag | File |", "| --- | --- |", f"| `@{p['video_tag']}` (video) | `{p['blockout']}` |"]  # fmt: skip
    lines += [f"| `@{r['tag']}` | `{r['file']}` |" for r in p["refs"]]
    lines += ["", "## 1. Reference images (Nano Banana Pro)", ""]
    for r in p["refs"]:
        lines += [f"### @{r['tag']} — {r.get('aspect', '16:9')}", "", r["prompt"], ""]
    lines += ["## 2. Video (Seedance 2.5, reference to video)", "",
              f"duration {p['seconds']:g} · aspect ratio {p['aspect']} · 1080p if the plan allows it · audio "
              + ("on" if p["audio"] else "off"), "", "```text", video_prompt(p), "```", ""]  # fmt: skip
    return "\n".join(lines)


def cowork(p):
    tags = ", ".join(f"{r['file']} @{r['tag']}" for r in p["refs"])
    order = ", ".join("@" + r["tag"] for r in p["refs"])
    return f"""# {p["title"]} — Blender blockout → Nano Banana Pro → Seedance 2.5

{p.get("logline", "")}

## Paste into Claude Cowork

1. Open a chat with the Higgsfield connector and give it access to this folder (`{p["slug"]}`).
2. Paste the prompt below.

```text
I have a {p["seconds"]:g} second shot blocked out in Blender in the folder {p["slug"]}. Read COWORK.md and
PROMPTS.md, and watch {p["blockout"]}: it is the camera, staging and action reference for the final
video. Do not invent camera motion, cuts or blocking: they come from the blockout.

Use the Higgsfield connector. Work in this order and wait for my approval at each STOP.

STEP 1 - REFERENCE IMAGES (Nano Banana Pro)
Generate the images in PROMPTS.md section 1, each prompt exactly, at the aspect ratio next to it
and the highest resolution my plan allows. Save each one at its file path ({tags}).
STOP: show me the images. Redo any I reject before moving on.

STEP 2 - VIDEO (Seedance 2.5, reference to video)
One generation: video reference {p["blockout"]} tagged @{p["video_tag"]}; image references {order};
the prompt in PROMPTS.md section 2, word for word; duration {p["seconds"]:g}, aspect ratio
{p["aspect"]}, 1080p if my plan allows it (otherwise 720p), audio {"ON" if p["audio"] else "OFF"}.
If the tool takes references as an ordered list instead of tags, keep that order. If Seedance 2.5
reference-to-video is not available, tell me which video-reference tools exist and wait. If the
generator refuses the prompt, show me its exact message instead of rewording it.
Save the result as higgsfield/{p["slug"]}.mp4.
STOP: show me the clip.

RULES
- Before every generation, tell me the tool, the settings and the credit cost, and wait for my OK.
- If a model, tag or setting named here does not exist in the connector, say so instead of
  picking another one.
- Log every generation in higgsfield/log.md: step, tool, settings, seed (if any), credits.
```
"""


def bundle(p, folder):
    base = os.path.splitext(p["blockout"])[0]
    files = [
        "GUION.md",
        "PROMPTS.md",
        "COWORK.md",
        p["blockout"],
        base + "_first.png",
        base + "_contact.jpg",
    ]
    files += [f for f in os.listdir(folder) if f.endswith((".blend", ".py")) and f != "kit.py"]
    out = os.path.join(folder, f"{p['slug']}_kit.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            path = os.path.join(folder, f)
            if os.path.exists(path):
                z.write(path, f"{p['slug']}/{f}")
            else:
                print(f"  missing (not zipped): {f}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("project")
    ap.add_argument("--out", help="folder (default: the project file's folder)")
    ap.add_argument("--zip", action="store_true")
    a = ap.parse_args()
    p = load(a.project)
    folder = a.out or os.path.dirname(os.path.abspath(a.project))
    for name, text in (
        ("GUION.md", guion(p)),
        ("PROMPTS.md", prompts(p)),
        ("COWORK.md", cowork(p)),
    ):
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"wrote {name}")
    if a.zip:
        print(f"wrote {bundle(p, folder)}")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
