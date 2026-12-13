#!/usr/bin/env python3
"""Turn a still.py output folder into an upload pack for a video model. Pure Python + plate_lint.

python3 pack_shot.py --dir packs/S010 --move orbit --subject "a glass perfume bottle" \
    --keep "bottle shape, gold cap, FORGE label, lighting" --speed slow [--model higgsfield]

--model higgsfield  preset.txt with a verified Camera Controls name (presets/higgsfield_map.json)
--model kling       kling.json: camera_control for the moves the public docs define, or image_tail
--model generic     any image-to-video model: the move lives in the prompt
--model reference   a model that takes a reference video: needs guide.py output in the folder
Never two moves: when the plates or the guide clip already carry the camera, the prompt and
the preset only hold. --move defaults to the move move.py baked (still.json). Lints every
plate first and refuses to pack a failing one (--force overrides).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS = os.path.join(os.path.dirname(HERE), "presets")
MAP = os.path.join(PRESETS, "higgsfield_map.json")
MODELS_JSON = os.path.join(PRESETS, "models.json")
MODELS = ("higgsfield", "kling", "generic", "reference")
SPEEDS = {"slow": "slow and steady", "medium": "moderate, even pace", "fast": "fast but controlled"}
NEGATIVE = (
    "morphing, subject changes shape, warping at the frame edges, "
    "flicker, camera drift, extra objects, melting, jitter"
)
REFERENCE_LINE = (
    "Follow the reference video exactly for the camera path, timing and the placement of "
    "every shape; it is a grey layout guide, so take materials, colour and light from the image."
)
SUBJECT_REFERENCE_LINE = (
    "The camera is locked. Follow the reference video exactly for the rotation and timing of the "
    "subject; it is a grey layout guide, so take materials, colour and light from the image."
)
# what can carry the camera for each model; anything else fails before a render
CARRY = {
    "higgsfield": ("preset", "pair"),
    "kling": ("preset", "pair"),
    "generic": ("preset", "pair"),
    "reference": ("guide",),
}
AMBIGUOUS = {"turntable": ("camera_turntable", "subject_turntable")}


SEEDANCE_ASPECTS = ("16:9", "4:3", "1:1", "3:4", "9:16", "21:9")


def seedance_request(seconds, aspect):
    """Seedance 2.5 reference-to-video body (docs.higgsfield.ai, read 2026-11-30).
    The Blender clip drives the motion, the photoreal first frame drives the look."""
    return {
        "_endpoint": "bytedance/seedance-2.5/reference-to-video",
        "_source": "https://docs.higgsfield.ai/docs/models/seedance-2-5/reference-to-video",
        "_verified_at": "2026-11-30",
        "_note": "replace the URLs with public links to guide.mp4 and to the photoreal first frame",
        "video_urls": ["<public URL of guide.mp4>"],
        "image_urls": ["<public URL of the photoreal start frame>"],
        "duration": min(30, max(4, math.ceil(seconds))),
        "aspect_ratio": aspect if aspect in SEEDANCE_ASPECTS else "16:9",
        "resolution": "1080p",
        "generate_audio": False,
    }


def resolve(move, mapping=None):
    mapping = mapping or json.load(open(MAP, encoding="utf-8"))
    if move in AMBIGUOUS:
        cam, subj = AMBIGUOUS[move]
        raise SystemExit(
            f"move {move!r} is ambiguous: use {cam} (the camera goes round a still subject; what "
            f"move.py bakes) or {subj} (the subject turns, the camera is locked)"
        )
    key = mapping["aliases"].get(move, move)
    if key not in mapping["moves"]:
        raise SystemExit(f"move {move!r} not in {MAP}; add it or use an alias")
    return key, mapping["moves"][key]


def choose(entry, mapping, has_end):
    """Never two moves: (preset, describe_camera). A start/end pair already
    carries the camera, so the preset only holds and the prompt describes the subject."""
    if has_end:
        return mapping["hold_presets"][0], False
    return entry["preset"], True


def kling_request(key, has_end, models=None):
    """(request fields, describe_camera) from the documented Kling fields only."""
    k = (models or json.load(open(MODELS_JSON, encoding="utf-8")))["kling"]
    if has_end:  # the pair carries the move: no camera_control on top
        return {k["end_frame_field"]: "end plate", "_note": k["end_frame_note"]}, False
    cc = k["camera_control"]
    axis = cc["moves"].get(key)
    if not axis:
        return {
            "_note": f"{key}: no documented camera_control axis, move described in the prompt"
        }, True
    config = dict.fromkeys(("horizontal", "vertical", "pan", "tilt", "roll", "zoom"), 0)
    for name, sign in axis.items():
        config[name] = sign * cc["strength"]
    check_camera_config(config, cc["range"])
    lo, hi = cc["range"]
    note = f"{cc['rule']}; range {lo}..{hi}; strength {cc['strength']} is a starting point"
    return {"camera_control": {"type": cc["type"], "config": config}, "_note": note}, False


def check_camera_config(config, limits):
    """Documented rule: exactly one non-zero axis, inside the range. Not an assert: -O drops those."""
    lo, hi = limits
    bad = {
        k: v
        for k, v in config.items()
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi
    }
    if bad:
        raise SystemExit(f"kling camera_control outside {lo}..{hi}: {bad}; fix presets/models.json")
    if sum(1 for v in config.values() if v) != 1:
        raise SystemExit(
            f"kling camera_control needs exactly one non-zero axis, got {config}; fix presets/models.json"
        )


def prompt_text(subject, entry, keep, speed, describe_camera=True, extra=None, subject_motion=None):
    move = f" {entry['direction'][0].upper()}{entry['direction'][1:]}." if describe_camera else ""
    hold = (
        []
        if describe_camera
        else ["The camera move is already in the keyframes; add no camera motion."]
    )
    return (
        "\n".join(
            [
                f"{subject}.{move}",
                *(extra or hold),
                *([f"Subject motion: {subject_motion}."] if subject_motion else []),
                f"Keep identical: {keep}.",
                f"Speed: {SPEEDS[speed]}.",
                "Preserve the physical proportions of the subject throughout the shot.",
            ]
        )
        + "\n"
    )


def lint_all(plates, key, profile):
    sys.path.insert(0, HERE)
    import plate_lint

    lines, failed = [], False
    for p in plates:
        fails, warns, _ = plate_lint.lint(p, key, profile)
        failed |= bool(fails)
        lines += [f"- {os.path.basename(p)}: {'FAIL' if fails else 'OK'}"]
        lines += [f"  - {x}" for x in fails + warns]
    return lines, failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--move", help="default: the move baked by move.py (still.json)")
    ap.add_argument("--subject", required=True, help="what is in the plate, plainly")
    ap.add_argument("--keep", default="geometry and light")
    ap.add_argument("--subject-motion", help="what the subject does; never the camera")
    ap.add_argument("--speed", choices=list(SPEEDS), default="slow")
    ap.add_argument("--model", choices=MODELS, default="higgsfield")
    ap.add_argument("--force", action="store_true", help="pack even if plate_lint fails")
    ap.add_argument("--profile", choices=["plate", "clay", "packshot"], default="plate")
    a = ap.parse_args()

    meta = json.load(open(os.path.join(a.dir, "still.json"), encoding="utf-8"))
    baked = (meta.get("move") or {}).get("move")
    move = a.move or {"turntable": "camera_turntable"}.get(baked, baked)  # what old packs baked
    if not move:
        sys.exit("no --move and still.json has none: pass --move or bake one with move.py")
    plates = [
        os.path.join(a.dir, f)
        for r, f in meta["files"].items()
        if f.endswith(".png") and r != "mask"
    ]
    if not plates:
        sys.exit("no PNG plates in still.json (control EXRs are not uploaded)")
    guide = None
    if a.model == "reference":
        gpath = os.path.join(a.dir, "guide.json")
        if not os.path.exists(gpath):
            sys.exit(
                "--model reference needs guide.py output here: blender -b scene.blend -P guide.py -- --out "
                + a.dir
            )
        guide = json.load(open(gpath, encoding="utf-8"))

    key, entry = resolve(move)
    lint_lines, failed = lint_all(plates, key, a.profile)
    if failed and not a.force:
        print("\n".join(lint_lines))
        sys.exit("plate_lint failed; fix the plate or pass --force")

    mapping = json.load(open(MAP, encoding="utf-8"))
    has_end = "end" in meta["files"]
    extra, model_lines, request = None, [], None
    if a.model == "higgsfield":
        chosen, describe = choose(entry, mapping, has_end)
        carried = (
            "the start/end pair" if not describe else ("the preset" if chosen else "the prompt")
        )
        preset = chosen or "none (the prompt describes the move)"
        if not describe:
            preset += " (hold: the start/end pair already carries the move)"
        model_lines = [
            f"- `preset.txt`: Camera Controls preset to pick: {preset}",
            (
                f"Preset verified in the UI: {'yes' if entry['verified'] else 'no, confirm the name first'} "
                f"({entry.get('verified_at', 'no date')})."
                if chosen
                else "No Camera Controls preset for this move: leave it empty, prompt.txt carries the camera."
            ),
        ]
    elif a.model == "kling":
        chosen = None
        request, describe = kling_request(key, has_end)
        carried = (
            "the start/end pair"
            if has_end
            else ("camera_control" if not describe else "the prompt")
        )
        if carried == "camera_control":
            extra = ["The camera move is set by camera_control; add no other camera motion."]
        model_lines = [
            "- `kling.json`: request fields from the public docs; set them in your client or API call",
            f"  - {request.get('_note', '')}",
        ]
    elif a.model == "generic":
        chosen, describe = None, not has_end
        carried = "the start/end pair" if has_end else "the prompt"
        model_lines = [
            "- Any image-to-video model: upload the start plate (and the end plate if the model takes one)."
        ]
    else:  # reference
        turns = entry.get("moves") == "subject"
        chosen, describe = None, False
        extra = [SUBJECT_REFERENCE_LINE if turns else REFERENCE_LINE]
        carried = "the reference clip"
        files = guide["files"]
        model_lines = [
            f"- `{files['guide']}`: upload as the reference video ({guide['seconds']} s, {guide.get('fps_ratio') or format(guide['fps'], 'g')} fps)",
            "- Start keyframe: composition guide. Upload the approved photoreal frame as the look reference.",
        ]
        model_lines += [
            f"- `{files[k]}`: optional {label} conditioning"
            for k, label in (("depth", "depth"), ("mask_clip", "subject mask"))
            if k in files
        ]
        model_lines += [
            "- `camera.json`: per-frame camera (Blender and OpenCV) for camera-conditioned models",
            "",
            'Two steps, the same route as "animate in Blender, make it real with AI":',
            (
                "1. Review `look.png` against the start plate and approve the appearance frame."
                if os.path.isfile(os.path.join(a.dir, "look.png"))
                else "1. Make a photoreal appearance frame that keeps the start plate's framing."
            ),
            "2. Seedance 2.5 reference-to-video (Higgsfield): `seedance.json` holds the request;"
            " the guide clip is the motion reference, the photoreal frame the look reference.",
        ]
        request = seedance_request(guide["seconds"], meta.get("aspect", "16:9"))
        if guide["seconds"] < 4:
            model_lines.append(
                f"- WARNING: the guide is {guide['seconds']} s; Seedance 2.5 and Genjutsu need 4 s"
                " or more. Rerun forge with --seconds 4 or longer."
            )

    subject_motion = a.subject_motion
    if entry.get("moves") == "subject" and carried != "the reference clip":
        extra, describe = ["The camera is locked."], False
        carried = "nobody (locked); the subject turns by " + (
            f"preset {chosen}" if chosen else "the prompt"
        )
        subject_motion = "; ".join(filter(None, (entry["subject_direction"], subject_motion)))

    write = lambda name, text: open(os.path.join(a.dir, name), "w", encoding="utf-8").write(text)  # noqa: E731
    for stale in ("preset.txt", "kling.json", "seedance.json"):  # left by a pack for another model
        if os.path.exists(os.path.join(a.dir, stale)):
            os.remove(os.path.join(a.dir, stale))
    write(
        "prompt.txt",
        prompt_text(a.subject, entry, a.keep, a.speed, describe, extra, subject_motion),
    )
    write("negative.txt", NEGATIVE + "\n")
    if a.model == "higgsfield":
        write("preset.txt", (chosen or "none") + "\n")
    if request is not None:
        name = "seedance.json" if a.model == "reference" else "kling.json"
        write(name, json.dumps(request, indent=2) + "\n")
    files = "\n".join(
        f"- `{f}`: " + ("subject mask, white on black" if role == "mask" else f"{role} keyframe")
        for role, f in meta["files"].items()
    )
    write(
        "README.md",
        (
            f"# Pack {meta['shot']} for {a.model}\n\n"
            f"Plate target `{meta['target']}`, {meta['aspect']}, {meta['resolution'][0]}x{meta['resolution'][1]}, "
            f"{meta['lens_mm']} mm. Move `{key}`, carried by {carried}; margin required: {entry['margin']}.\n\n"
            f"{files}\n"
            "- `prompt.txt`: paste as the prompt\n"
            "- `negative.txt`: negative prompt, if the model takes one\n"
            "- `still.json`: frame, camera and lens of the render\n"
            + "\n".join(model_lines)
            + f"\n\n## plate_lint (profile {a.profile})\n\n"
            + "\n".join(lint_lines)
            + "\n"
        ),
    )
    with open(os.path.join(a.dir, "pack.json"), "w", encoding="utf-8") as fh:
        json.dump(
            {"model": a.model, "move": key, "moves": entry.get("moves", "camera"),
             "carried_by": carried, "preset": chosen, "subject_motion": subject_motion},
            fh, indent=2,
        )  # fmt: skip
    print(f"pack ready for {a.model}: {a.dir} (move {key}, camera carried by {carried})")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
