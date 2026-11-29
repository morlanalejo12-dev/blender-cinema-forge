#!/usr/bin/env python3
"""Turn a still.py output folder into an image-to-video upload pack. Pure Python + plate_lint.

python3 pack_shot.py --dir packs/S010 --move orbit --subject "a glass perfume bottle" \
    --keep "bottle shape, gold cap, FORGE label, lighting" --speed slow

Writes prompt.txt, preset.txt, negative.txt and README.md next to still.json and the
start/end plates. Lints every plate first and refuses to pack a failing one (--force overrides).
"""

from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(os.path.dirname(HERE), "presets", "higgsfield_map.json")
SPEEDS = {"slow": "slow and steady", "medium": "moderate, even pace", "fast": "fast but controlled"}
NEGATIVE = (
    "morphing, subject changes shape, warping at the frame edges, label or logo changes, "
    "text distortion, flicker, scale change, camera drift, extra objects, melting, jitter"
)


def resolve(move, mapping=None):
    mapping = mapping or json.load(open(MAP, encoding="utf-8"))
    key = mapping["aliases"].get(move, move)
    if key not in mapping["moves"]:
        raise SystemExit(f"move {move!r} not in {MAP}; add it or use an alias")
    return key, mapping["moves"][key]


def choose(entry, mapping, has_end):
    """Never two moves: (preset, describe_camera). A start/end pair of a baked move already
    carries the camera, so the preset only holds and the prompt describes the subject."""
    if entry.get("applies_when") == "baked_move" and has_end:
        return mapping["hold_presets"][0], False
    return entry["preset"], True


def prompt_text(subject, entry, keep, speed, describe_camera=True):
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
                *hold,
                f"Keep identical: {keep}.",
                f"Speed: {SPEEDS[speed]}.",
                "No change of scale of the subject.",
            ]
        )
        + "\n"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--move", required=True)
    ap.add_argument("--subject", required=True, help="what is in the plate, plainly")
    ap.add_argument("--keep", default="geometry, label, logo, lighting")
    ap.add_argument("--speed", choices=list(SPEEDS), default="slow")
    ap.add_argument("--force", action="store_true", help="pack even if plate_lint fails")
    ap.add_argument("--profile", choices=["plate", "clay", "packshot"], default="plate")
    a = ap.parse_args()

    meta = json.load(open(os.path.join(a.dir, "still.json"), encoding="utf-8"))
    plates = [
        os.path.join(a.dir, f)
        for r, f in meta["files"].items()
        if f.endswith(".png") and r != "mask"
    ]
    if not plates:
        sys.exit("no PNG plates in still.json (control EXRs are not uploaded)")

    sys.path.insert(0, HERE)
    import plate_lint

    key, entry = resolve(a.move)
    lint_lines, failed = [], False
    for p in plates:
        fails, warns, _ = plate_lint.lint(p, key, a.profile)
        failed |= bool(fails)
        lint_lines += [f"- {os.path.basename(p)}: {'FAIL' if fails else 'OK'}"]
        lint_lines += [f"  - {x}" for x in fails + warns]
    if failed and not a.force:
        print("\n".join(lint_lines))
        sys.exit("plate_lint failed; fix the plate or pass --force")

    mapping = json.load(open(MAP, encoding="utf-8"))
    chosen, describe = choose(entry, mapping, "end" in meta["files"])
    preset = chosen or "none (static plate, move described in prompt.txt)"
    if not describe:
        preset += " (hold: the start/end pair already carries the move)"
    write = lambda name, text: open(os.path.join(a.dir, name), "w", encoding="utf-8").write(text)  # noqa: E731
    write("prompt.txt", prompt_text(a.subject, entry, a.keep, a.speed, describe))
    write("preset.txt", (chosen or "none") + "\n")
    write("negative.txt", NEGATIVE + "\n")
    files = "\n".join(
        f"- `{f}`: " + ("subject mask, white on black" if role == "mask" else f"{role} keyframe")
        for role, f in meta["files"].items()
    )
    write(
        "README.md",
        (
            f"# Pack {meta['shot']}\n\n"
            f"Plate target `{meta['target']}`, {meta['aspect']}, {meta['resolution'][0]}x{meta['resolution'][1]}, "
            f"{meta['lens_mm']} mm.\n\n"
            f"{files}\n"
            "- `prompt.txt`: paste as the prompt; it names the move and what must stay identical\n"
            f"- `preset.txt`: motion preset to pick in the UI: {preset}\n"
            "- `negative.txt`: negative prompt, if the model takes one\n"
            "- `still.json`: frame, camera and lens of the render\n\n"
            f"Move `{key}`, margin required: {entry['margin']}. Preset verified in the UI: "
            f"{'yes' if entry['verified'] else 'no, confirm the name before generating'}.\n\n"
            f"## plate_lint (profile {a.profile})\n\n" + "\n".join(lint_lines) + "\n"
        ),
    )
    print(f"pack ready: {a.dir} (move {key}, preset {preset})")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
