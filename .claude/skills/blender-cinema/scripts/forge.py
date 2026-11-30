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

A whole shot list (assets/shotlist.schema.json) in one go, one pack per shot in --out/<id>:
python3 forge.py --shots shotlist.json --model kling --out packs [--subject "default subject"]
Per shot: subject (or description), camera_move, duration_frames / project fps, project aspect;
optional purpose, subject_file and model. A failed shot is reported and the rest still run.

Your own scene instead of a built one (--scene): the move, plates and pack run on a copy of it.
Live Blender: through the MCP, save a copy of the open scene
(bpy.ops.wm.save_as_mainfile(filepath=..., copy=True)) and pass it here. The scene needs an
active camera; the subject objects share a name prefix (--subject-prefix, default SUBJECT).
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
import blenderbin  # noqa: E402
import move as move_mod  # noqa: E402  (pure math part; no bpy needed)
import pack_shot  # noqa: E402
import verify_presets  # noqa: E402

QUALITY = {"draft": ("1280", "32"), "final": ("2048", "128")}  # long edge, samples
EXAMPLES = """
Examples:
  forge.py --subject "a ceramic vase" --move dolly_in --out packs/S010
  forge.py --subject "a bottle" --subject-file bottle.glb --move orbit --model kling --out packs/S020
  forge.py --subject "a bottle" --move orbit --model reference --seconds 5 --out packs/S030
  forge.py --shots shotlist.json --model higgsfield --out packs

After it: submit.py <pack> writes the request for the model; collect.py fetches the result.
Blender is found without PATH (set BLENDER to override). BCF_DEBUG=1 shows tracebacks.
"""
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


def shot_args(shot, project, base, out, here=None):
    """Command-line args to forge one shot of a shot list."""
    here = here or os.path.dirname(os.path.abspath(project.get("_path", ".")))
    fps = project.get("fps", 24)
    subject = shot.get("subject") or base.get("subject") or shot["description"]
    args = [
        "--subject", subject,
        "--move", shot.get("camera_move", "static"),
        "--seconds", f"{shot['duration_frames'] / fps:g}",
        "--aspect", project.get("aspect", base.get("aspect", "16:9")),
        "--model", shot.get("model", base["model"]),
        "--purpose", shot.get("purpose", base["purpose"]),
        "--quality", base["quality"],
        "--engine", base.get("engine") or "cycles",
        "--out", os.path.join(out, shot["id"]),
    ]  # fmt: skip
    sf = shot.get("subject_file") or base.get("subject_file")
    if sf:
        args += ["--subject-file", sf if os.path.isabs(sf) else os.path.join(here, sf)]
    if base.get("scene") and not sf:
        args += ["--scene", os.path.abspath(base["scene"])]
    if base.get("subject_prefix", "SUBJECT") != "SUBJECT":
        args += ["--subject-prefix", base["subject_prefix"]]
    return args


def batch(a):
    data = json.load(open(a.shots, encoding="utf-8"))
    project, shots = data.get("project", {}), data["shots"]
    project["_path"] = a.shots
    base = {
        k: getattr(a, k)
        for k in ("subject", "model", "purpose", "quality", "subject_file", "engine", "scene")
    }
    base["subject_prefix"] = a.subject_prefix
    done, failed = [], []
    for shot in shots:
        print(f"######## {shot['id']}: {shot.get('description', '')}", flush=True)
        cmd = [sys.executable, os.path.abspath(__file__), *shot_args(shot, project, base, a.out)]
        if a.force:
            cmd.append("--force")
        (done if subprocess.run(cmd).returncode == 0 else failed).append(shot["id"])
    print(f"batch: {len(done)}/{len(shots)} packs in {os.path.abspath(a.out)}", end="")
    print(f"; failed: {', '.join(failed)}" if failed else "")
    if failed:
        sys.exit(1)


def preview(out, meta):
    """One glance: plates, mask and (with a guide) the middle frame of guide and depth."""
    if not shutil.which("ffmpeg"):
        return
    ins = [["-i", os.path.join(out, f)] for f in meta["files"].values() if f.endswith(".png")]
    g = os.path.join(out, "guide.json")
    if os.path.exists(g):
        gd = json.load(open(g, encoding="utf-8"))
        mid = f"{gd['seconds'] / 2:.3f}"
        for clip in ("guide.mp4", "depth.mp4"):
            if os.path.exists(os.path.join(out, clip)):
                ins.append(["-ss", mid, "-i", os.path.join(out, clip)])
    if len(ins) < 2:
        return
    fc = "".join(f"[{i}]scale=-2:360,setsar=1[v{i}];" for i in range(len(ins)))
    fc += "".join(f"[v{i}]" for i in range(len(ins))) + f"hstack={len(ins)}"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", *sum(ins, []), "-filter_complex", fc,
         "-frames:v", "1", os.path.join(out, "preview.jpg")],
        check=False,
    )  # fmt: skip


def main():
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog=__doc__.split("\n", 2)[2] + EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--subject", help="what is in the shot, plainly (required without --shots)")
    ap.add_argument("--shots", help="shot list JSON: one pack per shot in --out/<id>")
    ap.add_argument(
        "--purpose",
        default="packshot",
        choices=["packshot", "hero", "establishing", "character", "abstract"],
        help="picks the set: packshot=product_void, hero/character=portrait_stage, "
        "establishing=landscape_layer, abstract=abstract_loop (default: packshot)",
    )
    ap.add_argument(
        "--move", default="static", help="move key or alias from presets/higgsfield_map.json"
    )
    ap.add_argument(
        "--model",
        default="higgsfield",
        choices=pack_shot.MODELS,
        help="which video model the pack is for (default: higgsfield)",
    )
    ap.add_argument(
        "--carry", choices=["preset", "pair", "guide"], help="override the model's default carrier"
    )
    ap.add_argument("--out", required=True, help="pack folder (scene and brief go in it too)")
    ap.add_argument("--subject-file", help="your model: .glb .gltf .obj .fbx .stl .ply .usd*")
    ap.add_argument("--scene", help="your .blend (e.g. a copy of the live MCP scene): no build")
    ap.add_argument("--subject-prefix", default="SUBJECT", help="name prefix of the subject")
    ap.add_argument("--aspect", default="16:9", help="16:9, 9:16, 1:1, 4:5, 2.39:1 or 21:9")
    ap.add_argument("--seconds", type=float, default=5.0, help="length of the move (Seedance: 4+)")
    ap.add_argument(
        "--keep",
        default="shape, proportions, label, lighting",
        help="what the prompt asks the model to keep identical",
    )
    ap.add_argument(
        "--quality",
        choices=list(QUALITY),
        default="draft",
        help="draft: 1280 px, 32 samples; final: 2048 px, 128",
    )
    ap.add_argument(
        "--target",
        choices=["plate", "clay"],
        default="plate",
        help="clay: grey shapes only, no materials",
    )
    ap.add_argument("--force", action="store_true", help="pack even if plate_lint fails")
    ap.add_argument(
        "--engine",
        choices=["cycles", "eevee"],
        default="cycles",
        help="eevee: seconds per plate on any GPU, iGPU included; cycles: cleaner reflections",
    )
    a = ap.parse_args()

    blender = blenderbin.require()
    if a.shots:
        return batch(a)
    if not a.subject:
        sys.exit("--subject is required (or pass --shots)")
    if a.subject_file and not os.path.exists(a.subject_file):
        sys.exit(f"--subject-file {a.subject_file} not found")
    if a.scene and a.subject_file:
        sys.exit("--scene and --subject-file exclude each other: import the model into the scene")
    if a.scene and not os.path.exists(a.scene):
        sys.exit(f"--scene {a.scene} not found")
    key, entry = pack_shot.resolve(a.move)
    carry = resolve_carry(a.model, a.carry, key)
    if warn := verify_presets.stale_warning(entry):
        print(warn, file=sys.stderr)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    py = sys.executable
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
    if a.scene:  # a copy, so nothing touches the user's file
        if os.path.abspath(a.scene) != os.path.abspath(scene):
            shutil.copyfile(a.scene, scene)
        print("== scene")
        print(f"your scene: {os.path.abspath(a.scene)}")
    else:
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
                "--subject",
                a.subject_prefix,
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
        "--subject",
        a.subject_prefix,
        "--engine",
        a.engine,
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
                "--subject",
                a.subject_prefix,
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

    preview(out, json.load(open(os.path.join(out, "still.json"), encoding="utf-8")))
    print(f"done: {out} ({a.model}, move {key}, carried by {carry}). Open README.md there.")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
