#!/usr/bin/env python3
"""One command from an idea (or your 3D model) to a checked upload pack for a video model.

python3 forge.py --subject "a glass perfume bottle" --purpose packshot --move orbit \
    --model higgsfield --out packs/S010 [--subject-file bottle.glb] [--quality final]

Runs intake.py -> build_scene.py -> move.py -> still.py -> guide.py -> pack_shot.py and
stops at the first failure with that step's message. How the camera move reaches the model
(--carry, never two at once):
  preset  one start plate; the model's preset or the prompt moves the camera (higgsfield default)
  pair    the move is baked: start and end plates match it exactly (kling and generic default)
  guide   the move is baked and rendered as a grey reference clip + depth + mask + camera.json
          (reference default)
Moves that cannot be baked (fpv, bullet_time, ...) fall back to preset.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import move as move_mod  # noqa: E402  (pure math part; no bpy needed)
import pack_shot  # noqa: E402

QUALITY = {"draft": ("1280", "32"), "final": ("2048", "128")}  # long edge, samples
DEFAULT_CARRY = {"higgsfield": "preset", "kling": "pair", "generic": "pair", "reference": "guide"}
PROFILE = {"product_void": "packshot"}  # intentional black void; the rest lint as plates


def step(name, cmd, quiet=True):
    print(f"== {name}")
    p = subprocess.run(cmd, capture_output=True, text=True)
    lines = [ln for ln in (p.stdout + p.stderr).splitlines() if ln.strip()]
    keep = (
        lines
        if (p.returncode or not quiet)
        else [
            ln
            for ln in lines
            if ln.startswith(
                (
                    "[",
                    "built",
                    "baked",
                    "plate",
                    "mask",
                    "guide",
                    "depth",
                    "wrote",
                    "pack",
                    "OK",
                    "WARN",
                )
            )
        ]
    )
    for ln in keep:
        print(f"   {ln}")
    if p.returncode:
        sys.exit(f"forge stopped at {name}; fix the message above and run again")


def resolve_carry(model, carry, key):
    """preset, pair or guide for this model and move; never two moves at once."""
    carry = carry or DEFAULT_CARRY[model]
    bakeable = key in move_mod.BAKEABLE
    if model == "reference":
        if carry != "guide":
            sys.exit("--model reference needs --carry guide (the clip carries the camera)")
        if not bakeable:
            sys.exit(f"{key} cannot be baked, so there is no guide clip; pick a bakeable move")
        return "guide"
    if carry in ("pair", "guide") and not bakeable:
        print(f"   [forge] {key} cannot be baked: the camera is carried by the preset/prompt")
        return "preset"
    if carry == "pair" and key == "static":
        return "preset"  # nothing to pair: one plate
    return carry


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--subject", required=True, help="what is in the shot, plainly")
    ap.add_argument(
        "--purpose",
        default="packshot",
        choices=["packshot", "hero", "establishing", "character", "abstract"],
    )
    ap.add_argument(
        "--move", default="static", help="move key or alias from presets/higgsfield_map.json"
    )
    ap.add_argument("--model", default="higgsfield", choices=pack_shot.MODELS)
    ap.add_argument("--carry", choices=["preset", "pair", "guide"])
    ap.add_argument("--out", required=True, help="pack folder (scene and brief go in it too)")
    ap.add_argument("--subject-file", help="your model: .glb .gltf .obj .fbx .stl .ply .usd*")
    ap.add_argument("--aspect", default="16:9")
    ap.add_argument("--seconds", type=float, default=5.0)
    ap.add_argument("--keep", default="shape, proportions, label, lighting")
    ap.add_argument("--quality", choices=list(QUALITY), default="draft")
    ap.add_argument("--target", choices=["plate", "clay"], default="plate")
    ap.add_argument("--force", action="store_true", help="pack even if plate_lint fails")
    a = ap.parse_args()

    if not shutil.which("blender"):
        sys.exit("blender is not on PATH: install Blender 4.2+ (doctor.py --strict checks this)")
    if a.subject_file and not os.path.exists(a.subject_file):
        sys.exit(f"--subject-file {a.subject_file} not found")
    key, entry = pack_shot.resolve(a.move)
    carry = resolve_carry(a.model, a.carry, key)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    py, blender = sys.executable, "blender"
    script = lambda n: os.path.join(HERE, n)  # noqa: E731
    long_edge, samples = QUALITY[a.quality]

    preset = entry.get("preset") if entry.get("verified") else None
    brief = os.path.join(out, "brief.json")
    step(
        "intake",
        [
            py,
            script("intake.py"),
            "--from-flags",
            "--out",
            brief,
            "--subject",
            a.subject,
            "--purpose",
            a.purpose,
            "--move",
            preset or "no movement",
            "--aspect",
            a.aspect,
            "--duration-s",
            f"{a.seconds:g}",
            "--keep",
            a.keep,
        ],
    )
    archetype = json.load(open(brief, encoding="utf-8"))["archetype"]

    scene = os.path.join(out, "scene.blend")
    cmd = [
        py,
        script("build_scene.py"),
        "--archetype",
        archetype,
        "--brief",
        brief,
        "--out",
        scene,
        "--samples",
        samples,
    ]
    if a.subject_file:
        cmd += ["--subject-file", os.path.abspath(a.subject_file)]
    step("scene", cmd)

    if carry in ("pair", "guide"):
        moved = os.path.join(out, "scene_move.blend")
        step(
            "move",
            [
                py,
                script("move.py"),
                "--scene",
                scene,
                "--move",
                key,
                "--seconds",
                f"{a.seconds:g}",
                "--out",
                moved,
            ],
        )
        scene = moved

    cmd = [
        blender,
        "-b",
        scene,
        "--python-exit-code",
        "1",
        "-P",
        script("still.py"),
        "--",
        "--out",
        out,
        "--shot",
        os.path.basename(out),
        "--target",
        a.target,
        "--aspect",
        a.aspect,
        "--long-edge",
        long_edge,
        "--samples",
        samples,
        "--mask",
    ]
    if carry == "pair" and key != "static":
        cmd.append("--pair")
    step("plates", cmd)

    if carry == "guide":
        step(
            "guide",
            [
                blender,
                "-b",
                scene,
                "--python-exit-code",
                "1",
                "-P",
                script("guide.py"),
                "--",
                "--out",
                out,
                "--aspect",
                a.aspect,
                "--depth",
                "--mask",
            ],
        )

    cmd = [
        py,
        script("pack_shot.py"),
        "--dir",
        out,
        "--move",
        key,
        "--subject",
        a.subject,
        "--keep",
        a.keep,
        "--model",
        a.model,
        "--profile",
        "clay" if a.target == "clay" else PROFILE.get(archetype, "plate"),
    ]
    step("pack", cmd + (["--force"] if a.force else []), quiet=False)

    meta = json.load(open(os.path.join(out, "still.json"), encoding="utf-8"))
    pngs = [os.path.join(out, f) for r, f in meta["files"].items() if f.endswith(".png")]
    if shutil.which("ffmpeg") and len(pngs) > 1:  # one glance: plates and mask side by side
        ins = sum((["-i", p] for p in pngs), [])
        fc = "".join(f"[{i}]scale=-2:360[v{i}];" for i in range(len(pngs)))
        fc += "".join(f"[v{i}]" for i in range(len(pngs))) + f"hstack={len(pngs)}"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                *ins,
                "-filter_complex",
                fc,
                os.path.join(out, "preview.jpg"),
            ],
            check=False,
        )
    print(f"done: {out} ({a.model}, move {key}, carried by {carry}). Open README.md there.")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
