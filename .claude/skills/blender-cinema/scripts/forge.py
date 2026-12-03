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
Without --carry, moves that cannot be baked (fpv, bullet_time, ...) fall back to preset; an
explicit --carry the model or the move cannot use fails before rendering.

A whole shot list (assets/shotlist.schema.json) in one go, one pack per shot in --out/<id>:
python3 forge.py --shots shotlist.json --model kling --out packs [--subject "default subject"]
Every field in FIELDS can be set per shot or in project. Precedence: shot, project, command line,
built-in default; --override engine samples makes the command line win for those. A failed shot
is reported and the rest still run; when all pass, --out/sequence.json describes the whole piece.
A rerun replaces the pack only if every step passes; the earlier one stays in .bcf-previous.

Your own scene instead of a built one (--scene): the move, plates and pack run on a copy of it.
Live Blender: through the MCP, save a copy of the open scene
(bpy.ops.wm.save_as_mainfile(filepath=..., copy=True)) and pass it here. The scene needs an
active camera; the subject objects share a name prefix (--subject-prefix, default SUBJECT).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blenderbin  # noqa: E402
import manifest  # noqa: E402
import move as move_mod  # noqa: E402  (pure math part; no bpy needed)
import pack_shot  # noqa: E402
import timing  # noqa: E402
import verify_presets  # noqa: E402
import workdir  # noqa: E402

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
    """preset, pair or guide for this model and move; never two moves at once.
    An explicit --carry that cannot work fails here, before any render."""
    valid, bakeable = pack_shot.CARRY[model], key in move_mod.BAKEABLE
    if carry and carry not in valid:
        sys.exit(
            f"--carry {carry} does not work with --model {model}: its pack would not use it. "
            f"Use --model {model} --carry {valid[0]}"
            + (", or --model reference --carry guide" if carry == "guide" else "")
        )
    if model == "reference":
        if not bakeable:
            sys.exit(f"{key} cannot be baked, so there is no guide clip; pick a bakeable move")
        return "guide"
    if carry == "pair":
        why = None
        if not bakeable:
            why = f"{key} cannot be baked"
        elif key == "static" or key in move_mod.FULL_TURN:
            why = f"the first and last frames of {key} are the same image"
        if why:
            sys.exit(
                f"--carry pair: {why}. Use --model {model} --carry preset"
                + (", or --model reference --carry guide" if bakeable else "")
            )
    if carry:
        return carry
    default = DEFAULT_CARRY[model]
    if default == "pair" and not bakeable:
        print(f"   [forge] {key} cannot be baked: the camera is carried by the preset/prompt")
        return "preset"
    if default == "pair" and (key == "static" or key in move_mod.FULL_TURN):
        return "preset"  # nothing to pair: start and end are the same image
    return default


# shot-list field -> forge option. Order of precedence: shot, project, command line, default.
FIELDS = {
    "subject": "subject", "subject_file": "subject_file", "purpose": "purpose", "model": "model",
    "carry": "carry", "keep": "keep", "target": "target", "quality": "quality", "aspect": "aspect",
    "lens": "lens", "engine": "engine", "samples": "samples", "subject_motion": "subject_motion",
}  # fmt: skip
PLANNING = {
    "id", "duration_frames", "camera_move", "description", "title", "duration_s", "fps",
    "budget_gpu_minutes", "estimated_gpu_minutes", "notes", "_path",
}  # fmt: skip
ENGINES = {"CYCLES": "cycles", "BLENDER_EEVEE": "eevee", "BLENDER_EEVEE_NEXT": "eevee"}


def unused_fields(shot, project):
    """Fields that are legal in the list but never reach Blender or the pack."""
    return sorted((set(shot) | set(project)) - set(FIELDS) - PLANNING)


def shot_args(shot, project, base, out, here=None, override=()):
    """Command-line args to forge one shot of a shot list. Relative subject_file paths in the
    list start at the list's folder; the one from the command line starts at the current one."""
    here = here or os.path.dirname(os.path.abspath(project.get("_path", ".")))
    fps = timing.parse_fps(project.get("fps", 24))
    n = timing.whole(shot.get("duration_frames"), f"{shot.get('id')}: duration_frames")
    timing.check_shot(n, fps, shot["id"])
    got = {}
    for field, opt in FIELDS.items():
        sources = (shot, project) if opt not in override else ()
        src = next((s for s in sources if s.get(field) is not None), None)
        value = src[field] if src is not None else base.get(opt)
        if value is None:
            continue
        if opt in ("lens", "samples"):
            timing.number(value, f"{shot['id']}: {opt}")
        if opt == "engine":
            value = ENGINES.get(value, value)
        if opt == "subject_file" and not os.path.isabs(value):
            value = os.path.join(here if src is not None else os.getcwd(), value)
        got[opt] = value
    if "subject" not in got:
        got["subject"] = shot["description"]
    got.setdefault("aspect", "16:9")
    got.setdefault("engine", "cycles")
    args = ["--move", shot.get("camera_move", "static")]
    args += ["--seconds", f"{timing.seconds(n, fps):g}"]
    args += ["--frames", str(n), "--fps", timing.fps_str(fps)]
    args += ["--out", os.path.join(out, shot["id"])]
    for opt, value in got.items():
        args += [f"--{opt.replace('_', '-')}", str(value)]
    if base.get("scene") and "subject_file" not in got:
        args += ["--scene", os.path.abspath(base["scene"])]
    if base.get("subject_prefix", "SUBJECT") != "SUBJECT":
        args += ["--subject-prefix", base["subject_prefix"]]
    return args


def batch(a):
    data = json.load(open(a.shots, encoding="utf-8"))
    project, shots = data.get("project", {}), data["shots"]
    project["_path"] = a.shots
    ids = [s.get("id") for s in shots]
    if len(set(ids)) != len(ids) or not all(re.fullmatch(r"[A-Za-z0-9_-]+", str(i)) for i in ids):
        sys.exit("every shot needs its own id made of letters, numbers, - or _")
    base = {k: getattr(a, k) for k in set(FIELDS.values())}
    base |= {"scene": a.scene, "subject_prefix": a.subject_prefix}
    done, failed = [], []
    # every list error comes out before the first render
    cmds = [shot_args(s, project, base, a.out, override=a.override) for s in shots]
    for shot, args in zip(shots, cmds, strict=True):
        kv = dict(zip(args[::2], args[1::2], strict=True))
        resolve_carry(kv["--model"], kv.get("--carry"), pack_shot.resolve(kv["--move"])[0])
        for f in unused_fields(shot, project):
            print(f"[forge] {shot['id']}: {f!r} is planning data, it does not change the pack")
        for opt in a.override:
            print(f"[forge] {shot['id']}: --override {opt} = {base[opt]}")
    with workdir.lock(a.out):
        for shot, args in zip(shots, cmds, strict=True):
            print(f"######## {shot['id']}: {shot.get('description', '')}", flush=True)
            cmd = [sys.executable, os.path.abspath(__file__), *args, "--denoise", a.denoise]
            cmd += ["--no-preflight"] if done else []
            if a.force:
                cmd.append("--force")
            (done if subprocess.run(cmd).returncode == 0 else failed).append(shot["id"])
        if not failed:
            seq = manifest.sequence(a.out, ids)
            manifest.write_json(os.path.join(a.out, "sequence.json"), seq)
            print(
                f"sequence.json: {seq['timing']['frame_count']} frames, cuts {seq['approved']['cuts']}"
            )
        elif os.path.exists(os.path.join(a.out, "sequence.json")):
            print("[forge] WARN sequence.json is from an earlier run: some shots failed now")
    print(f"batch: {len(done)}/{len(shots)} packs in {os.path.abspath(a.out)}", end="")
    print(f"; failed: {', '.join(failed)}" if failed else "")
    if failed:
        sys.exit(1)


def preflight(engine, denoise):
    """Find out in seconds, before building and rendering, what would fail minutes later."""
    import doctor

    lacking = doctor.ffmpeg_missing(["guide"]) if shutil.which("ffmpeg") else ["ffmpeg"]
    if lacking:
        sys.exit(f"missing: {', '.join(lacking)}; run doctor.py for the install command")
    if engine == "cycles" and denoise == "on":
        state, detail = doctor.check_denoise()
        if state != "OK":
            sys.exit(detail)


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
    ap.add_argument("--frames", type=int, help="exact length; wins over --seconds")
    ap.add_argument("--fps", default="24", help="24, 25, 24000/1001, ...")
    ap.add_argument("--lens", type=float, help="mm; default the archetype's lens")
    ap.add_argument("--samples", type=int, help="render samples; default from --quality")
    ap.add_argument("--subject-motion", help="what the subject does; never the camera")
    ap.add_argument("--denoise", choices=["on", "off"], default="on")
    ap.add_argument(
        "--override",
        nargs="+",
        default=[],
        choices=sorted(set(FIELDS.values())),
        help="with --shots: the command line wins over the list for these options",
    )
    ap.add_argument("--no-preflight", action="store_true", help=argparse.SUPPRESS)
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
    rate = timing.parse_fps(a.fps)
    n = (
        timing.whole(a.frames, "--frames")
        if a.frames is not None
        else timing.frames(a.seconds, rate)
    )
    a.seconds = timing.check_shot(n, rate)
    note = timing.provider_note(a.model, n, rate)
    if note:
        print(f"[forge] WARN {note}")
    if not a.no_preflight:
        preflight(a.engine, a.denoise)
    final = os.path.abspath(a.out)
    with workdir.lock(final), workdir.staged(final) as out:
        made_by = build_pack(a, key, entry, carry, rate, n, blender, out, os.path.basename(final))
        for name in workdir.publish(out, final):
            print(f"[forge] your file was kept as {name}")
    print(
        f"done: {final} ({a.model}, move {key}, camera carried by {made_by}). Open README.md there."
    )


def build_pack(a, key, entry, carry, rate, n, blender, out, shot):
    """Every step, into the staging folder. Returns who carries the camera."""
    py = sys.executable
    script = lambda n: os.path.join(HERE, n)  # noqa: E731
    long_edge, samples = QUALITY[a.quality]
    samples = str(a.samples or samples)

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
            repr(a.seconds),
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
        "--frames",
        str(n),
        "--fps",
        timing.fps_str(rate),
    ]
    if a.lens:
        cmd += ["--lens", str(a.lens)]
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
                "--frames",
                str(n),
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
        shot,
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
        "--denoise",
        a.denoise,
        "--track",
        "first" if carry == "preset" else "all",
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
    if a.subject_motion:
        cmd += ["--subject-motion", a.subject_motion]
    step("pack", cmd + (["--force"] if a.force else []), quiet=False)

    preview(out, json.load(open(os.path.join(out, "still.json"), encoding="utf-8")))
    declared = {
        "subject": a.subject,
        "purpose": a.purpose,
        "move": key,
        "moves": entry.get("moves", "camera"),
        "model": a.model,
        "carry": carry,
        "keep": a.keep,
        "target": a.target,
        "quality": a.quality,
        "aspect": a.aspect,
        "lens_mm": a.lens,
        "samples": a.samples,
        "engine": a.engine,
        "denoise": a.denoise,
        "subject_motion": a.subject_motion,
        "subject_file": os.path.basename(a.subject_file) if a.subject_file else None,
        "camera_static": key in ("static", "subject_turntable", "rack_focus"),
    }
    data = manifest.build(out, shot, declared, rate, n)
    manifest.write_json(os.path.join(out, manifest.NAME), data)
    return data["declared"]["carried_by"]


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
