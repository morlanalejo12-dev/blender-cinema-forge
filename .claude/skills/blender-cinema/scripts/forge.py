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
--move baked --scene anim.blend: the scene is already keyed (animate.py: a car passing, a drone
landing); no camera move is added, the pair or the guide clip comes from its own frames.

A whole shot list (assets/shotlist.schema.json) in one go, one pack per shot in --out/<id>:
python3 forge.py --shots shotlist.json --model kling --out packs [--subject "default subject"]
Per shot: subject (or description), camera_move, duration_frames / project fps, project aspect;
optional purpose, subject_file and model. A failed shot is reported and the rest still run.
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
    if key == "baked":  # animate.py keyed the scene: the plates and clip come from its frames
        if carry == "preset":
            sys.exit("--move baked is already in the keyframes: --carry pair or guide, not preset")
        return "guide" if model == "reference" else (carry or "pair")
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


def warn_offscreen(out):
    """A pass or a fly-through can start with the subject out of frame: a start/end pair then
    shows an empty set and the model never learns what crosses it. Say so; the guide clip carries it."""
    import imgstats

    meta = json.load(open(os.path.join(out, "still.json"), encoding="utf-8"))
    mask = meta["files"].get("mask")
    if not mask:
        return
    bits = imgstats.mask_bits(imgstats.load(os.path.join(out, mask)))
    if sum(bits) / max(len(bits), 1) < 0.002:
        print(
            "   [forge] the subject is out of frame on the start plate (it enters later): "
            "a start/end pair cannot show what crosses; use --model reference (guide clip) "
            "or a path that starts in frame (depart, s_curve)"
        )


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
    return args


def batch(a):
    data = json.load(open(a.shots, encoding="utf-8"))
    project, shots = data.get("project", {}), data["shots"]
    project["_path"] = a.shots
    base = {
        k: getattr(a, k)
        for k in ("subject", "model", "purpose", "quality", "subject_file", "engine")
    }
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


def build_new(a, out, preset, samples, py, script):
    """intake + build_scene into --out: (scene path, archetype)."""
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
    return scene, archetype


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--subject", help="what is in the shot, plainly (required without --shots)")
    ap.add_argument("--shots", help="shot list JSON: one pack per shot in --out/<id>")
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
    ap.add_argument(
        "--scene",
        help="start from this .blend (a Director build) instead of intake + build_scene",
    )
    ap.add_argument(
        "--profile",
        choices=["plate", "clay", "packshot"],
        help="plate_lint profile; default from the archetype (with --scene: plate)",
    )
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
    key, entry = pack_shot.resolve(a.move)
    carry = resolve_carry(a.model, a.carry, key)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    py = sys.executable
    script = lambda n: os.path.join(HERE, n)  # noqa: E731
    long_edge, samples = QUALITY[a.quality]

    preset = entry.get("preset") if entry.get("verified") else None
    if a.scene:
        if not os.path.exists(a.scene):
            sys.exit(f"--scene {a.scene} not found")
        if a.subject_file:
            sys.exit("--scene already holds the subject; swap it with asset_swap.py instead")
        scene, archetype = os.path.abspath(a.scene), None
    else:
        scene, archetype = build_new(a, out, preset, samples, py, script)

    if key == "baked" and not a.scene:
        sys.exit("--move baked needs --scene: a .blend keyed by animate.py")
    if carry in ("pair", "guide") and key != "baked":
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
        "--engine",
        a.engine,
    ]
    if key == "baked" or (carry == "pair" and key != "static"):
        cmd.append("--pair")
    step("plates", cmd)

    if key == "baked" and carry == "pair":
        warn_offscreen(out)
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
        a.profile or ("clay" if a.target == "clay" else PROFILE.get(archetype, "plate")),
    ]
    step("pack", cmd + (["--force"] if a.force else []), quiet=False)

    preview(out, json.load(open(os.path.join(out, "still.json"), encoding="utf-8")))
    print(f"done: {out} ({a.model}, move {key}, carried by {carry}). Open README.md there.")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
