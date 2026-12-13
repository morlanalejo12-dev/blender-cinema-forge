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

Two camera options before the full render (orbits): --options bakes a short and a wide orbit
from the same start, lens, length, light and subject, renders start, middle and end of each at
preview size into --out/options/sheet.jpg and stops. --keep-visible label measures the label
(a material named label/etiqueta/logo/front, a FRONT empty, or --front) on every option.
--choose B packs exactly option B's baked camera; the choice is saved, so --choose alone continues
later without a new preview. Masks, depth and guide clips are rendered for the chosen option only.
python3 forge.py --subject "a jar of jam" --subject-file jar.glb --move orbit --model kling \
    --seconds 10 --lens 35 --keep-visible label --options --out packs/jar
python3 forge.py --out packs/jar --choose A
Already know the arc? Skip the options: --move orbit --arc 20 (+ counter-clockwise from above).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blenderbin  # noqa: E402
import intake  # noqa: E402
import manifest  # noqa: E402
import move as move_mod  # noqa: E402  (pure math part; no bpy needed)
import options as options_mod  # noqa: E402  (pure part; the Blender part runs in Blender)
import pack_shot  # noqa: E402
import timing  # noqa: E402
import workdir  # noqa: E402

QUALITY = {"draft": ("1280", "32"), "final": ("2048", "128")}  # long edge, samples
PREVIEW_SAMPLES = 16  # options sheet: enough to judge the arc and the label, not the look
RENDER = {
    "quality": "draft",
    "engine": "cycles",
    "denoise": "on",
}  # defaults; --choose keeps the preview's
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
                    "your",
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
    got.setdefault("subject", shot["description"])
    got.setdefault("aspect", "16:9")
    got.setdefault("engine", "cycles")
    args = ["--move", shot.get("camera_move", "static")]
    args += ["--seconds", f"{timing.seconds(n, fps):g}"]
    args += ["--frames", str(n), "--fps", timing.fps_str(fps)]
    args += ["--out", os.path.join(out, shot["id"])]
    for opt, value in got.items():
        args += [f"--{opt.replace('_', '-')}", str(value)]
    return args


def batch(a):
    data = json.load(open(a.shots, encoding="utf-8"))
    project, shots = data.get("project", {}), data["shots"]
    project["_path"] = a.shots
    ids = [s.get("id") for s in shots]
    if len(set(ids)) != len(ids) or not all(re.fullmatch(r"[A-Za-z0-9_-]+", str(i)) for i in ids):
        sys.exit("every shot needs its own id made of letters, numbers, - or _")
    base = {k: getattr(a, k) for k in set(FIELDS.values())}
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


def blender_step(name, blender, scene, script_name, *args):
    cmd = [blender, "-b", scene, "--python-exit-code", "1", "-P", os.path.join(HERE, script_name)]
    step(name, [*cmd, "--", *args])


def check_words(check):
    what = check.get("checked", "label")
    if check["status"] == "kept" and "worst_ratio" in check:
        return (
            f"label kept: the {what} keeps {check['worst_ratio']:.0%} or more of its frame-1 "
            f"facing area at every sampled frame, {check['end_ratio']:.0%} at the end"
        )
    if check["status"] == "turns away" and "worst_ratio" in check:
        return (
            f"label turns away: the {what} keeps {check['worst_ratio']:.0%} of its frame-1 facing "
            f"area at frame {check['worst_frame']} (minimum {check['minimum']:.0%})"
        )
    if "max_angle_deg" in check:
        return f"front {check['status']}: {check['end_angle_deg']:g} deg off at the end ({check['what']})"
    return f"label not measured: {check['why']}"


def option_flags(a):
    """The flags of --options mean nothing in the direct flow: stop before anything renders."""
    used = [
        name
        for name, on in (
            ("--arcs", a.arcs),
            ("--keep-visible", a.keep_visible),
            ("--front", a.front != "auto"),
            ("--direction", a.direction != "ccw"),
        )
        if on
    ]
    if a.options and (a.choose or a.shots):
        sys.exit("--options previews one shot and stops: run --choose after it, not with it")
    if used and not a.options and not a.choose:
        sys.exit(
            f"{', '.join(used)}: only with --options. For one orbit you already know, pass "
            "--arc DEGREES (negative = clockwise seen from above)"
        )


def preview_options(a, key, entry, rate, n, blender):
    """--options: every option baked from one prepared scene, previewed and compared; no pack."""
    if key != "orbit":
        sys.exit(f"--options compares orbits: use --move orbit, or drop --options for {key}")
    if a.arc is not None:
        sys.exit("--arc is a single orbit; with --options give each one in --arcs, e.g. 20,45")
    if a.carry == "preset":
        sys.exit("--options needs a baked camera: --carry pair (or --model reference)")
    carry = resolve_carry(a.model, a.carry or ("guide" if a.model == "reference" else "pair"), key)
    options_mod.parse_front(a.front)
    if a.subject_motion is None:  # an orbit, not a turntable: say so to the video model
        a.subject_motion = options_mod.STILL_SUBJECT
    if a.arcs:
        options_mod.parse_arcs(a.arcs)  # format errors before anything renders
    if not a.no_preflight:
        preflight(a.engine, a.denoise)
    py = sys.executable
    final = os.path.abspath(a.out)
    dest = os.path.join(final, options_mod.FOLDER)
    samples = str(a.samples or QUALITY[a.quality][1])
    with workdir.lock(final), workdir.staged(dest) as stage:
        scene, _ = build_scene(a, key, entry, "preset", rate, n, stage, samples)  # not moved yet
        base, info_path = os.path.join(stage, "base.blend"), os.path.join(stage, "base.json")
        args = ["prepare", "--seconds", repr(a.seconds), "--front", a.front]
        args += ["--out", base, "--info", info_path] + (["--face"] if a.keep_visible else [])
        blender_step("front", blender, scene, "options.py", *args)
        os.remove(scene)  # base.blend is the scene every option starts from
        info = json.load(open(info_path, encoding="utf-8"))
        limit = info["slow_orbit_limit_deg"]
        arcs = (
            options_mod.parse_arcs(a.arcs, limit, a.allow_fast)
            if a.arcs
            else options_mod.default_arcs(limit)
        )
        opts = []
        for oid, arc in zip(options_mod.IDS, arcs, strict=False):
            folder = os.path.join(stage, oid)
            os.makedirs(folder)
            moved = os.path.join(folder, "scene_move.blend")
            sarc = options_mod.signed(arc, a.direction)
            bake = [py, os.path.join(HERE, "move.py"), "--scene", base, "--move", key]
            bake += ["--frames", str(n), "--out", moved, f"--arc={sarc:g}"]
            step(
                f"option {oid}: bake {sarc:g} deg", bake + (["--allow-fast"] if arc > limit else [])
            )
            args = ["preview", "--id", oid, "--out", folder, "--long-edge", str(a.preview_edge)]
            args += ["--engine", a.engine, "--samples", str(PREVIEW_SAMPLES)]
            blender_step(f"option {oid}: preview", blender, moved, "options.py", *args, "--label")
            o = json.load(open(os.path.join(folder, "option.json"), encoding="utf-8"))
            o["direction"] = a.direction
            o["over_slow_limit"] = arc > limit
            o["scene_move_sha256"] = manifest.sha256(moved)
            o["label_check"] = options_mod.check(o, a.label_min)
            opts.append(o)
        shared = options_mod.check_shared(opts)
        orientation = None
        if info["front"] is None:
            side = os.path.join(stage, "orientation")
            args = ["orient", "--out", side, "--long-edge", str(a.preview_edge // 2)]
            blender_step("orientation", blender, base, "options.py", *args, "--engine", a.engine)
            cells = [os.path.join(side, f"side_{i}.png") for i in range(1, 5)]
            options_mod.sheet([cells[:2], cells[2:]], os.path.join(stage, "orientation.jpg"))
            orientation = f"{options_mod.FOLDER}/orientation.jpg"
        rows = [
            [os.path.join(stage, o["id"], o["cells"][r]) for r in options_mod.ROLES] for o in opts
        ]
        options_mod.sheet(rows, os.path.join(stage, "sheet.jpg"), cell_w=a.preview_edge)
        data = {
            "schema": options_mod.SCHEMA,
            "run_id": uuid.uuid4().hex,
            "request": {
                "subject": a.subject,
                "subject_file": os.path.basename(a.subject_file) if a.subject_file else None,
                "purpose": a.purpose,
                "move": key,
                "model": a.model,
                "carry": carry,
                "aspect": a.aspect,
                "frames": n,
                "fps": timing.fps_str(rate),
                "lens": a.lens,
                "keep": a.keep,
                "target": a.target,
                "quality": a.quality,
                "engine": a.engine,
                "samples": a.samples,
                "denoise": a.denoise,
                "subject_motion": a.subject_motion,
                "front": a.front,
                "keep_visible": a.keep_visible,
                "direction": a.direction,
                "arcs": arcs,
            },
            "base": info,
            "shared": shared,
            "label_min": a.label_min,
            "sheet": f"{options_mod.FOLDER}/sheet.jpg",
            "orientation": orientation,
            "options": opts,
        }
        manifest.write_json(os.path.join(stage, options_mod.OPTIONS), data)
        options_mod.publish(stage, dest)
    print(f"options: {os.path.join(dest, 'sheet.jpg')} (start | middle | end, one row each)")
    for o in opts:
        fast = " · over the slow-orbit limit" if o["over_slow_limit"] else ""
        print(f"   {o['id']} · {o['description']}{fast} · {check_words(o['label_check'])}")
    print(
        f"   same start, lens {shared['lens_mm']:g} mm, {shared['frame_count']} frames "
        f"({a.seconds:g} s), light and subject: checked"
    )
    if orientation:
        print(
            f"   the front is not known: look at {os.path.join(final, orientation)} and run "
            "again with --front +X|-X|+Y|-Y (the side that should face the camera)"
        )
    if os.path.exists(os.path.join(final, "option.json")):
        print(f"   the pack already in {a.out} comes from an earlier preview; --choose replaces it")
    letters = "|".join(o["id"] for o in opts)
    print(f"next: python3 {os.path.relpath(__file__)} --out {a.out} --choose {letters}")


def choose(a, blender, explicit):
    """--choose: the pack of one option of the last --options run, from its baked camera."""
    final = os.path.abspath(a.out)
    data = options_mod.load(final)
    oid = options_mod.saved_choice(final, data) if a.choose == "saved" else a.choose.strip().upper()
    opt = options_mod.pick(data, oid)
    root = os.path.join(final, options_mod.FOLDER)
    moved = os.path.join(root, oid, "scene_move.blend")
    if not os.path.exists(moved) or manifest.sha256(moved) != opt["scene_move_sha256"]:
        sys.exit(f"option {oid}: its baked scene is missing or changed; run --options again")
    req = data["request"]
    for k in ("subject", "subject_file", "purpose", "model", "aspect", "lens", "keep", "target"):
        setattr(a, k, req[k])
    a.subject_motion = req["subject_motion"]
    for k in RENDER:
        if k not in explicit:
            setattr(a, k, req[k])
    a.samples = a.samples if a.samples is not None else req["samples"]
    key, entry = pack_shot.resolve(req["move"])
    rate, n = timing.parse_fps(req["fps"]), req["frames"]
    a.seconds = timing.seconds(n, rate)
    if not a.no_preflight:
        preflight(a.engine, a.denoise)
    chosen = {"data": data, "option": opt, "root": root}
    with workdir.lock(final):
        options_mod.save_choice(final, data, oid)
        print(f"[forge] option {oid}: {opt['description']}; saved, --choose alone continues it")
        with workdir.staged(final) as out:
            made_by = build_pack(
                a, key, entry, req["carry"], rate, n, blender, out, os.path.basename(final), chosen
            )
            for name in workdir.publish(out, final):
                print(f"[forge] your file was kept as {name}")
    print(
        f"done: {final} ({a.model}, option {oid}: {opt['description']}, camera carried by "
        f"{made_by}). Open README.md there."
    )


def use_option(chosen, out, blender):
    """Brief, prepared scene and the option's baked scene into the pack; check the camera path."""
    root, opt, data = chosen["root"], chosen["option"], chosen["data"]
    shutil.copyfile(os.path.join(root, "brief.json"), os.path.join(out, "brief.json"))
    shutil.copyfile(os.path.join(root, "base.blend"), os.path.join(out, "scene.blend"))
    scene = os.path.join(out, "scene_move.blend")
    shutil.copyfile(os.path.join(root, opt["id"], "scene_move.blend"), scene)
    print("== scene")
    print(f"   option {opt['id']} as baked for the preview: {opt['description']}")
    probe = os.path.join(os.path.dirname(out), f".bcf-path-{os.getpid()}.json")
    try:
        blender_step("camera check", blender, scene, "options.py", "path", "--json", probe)
        got = json.load(open(probe, encoding="utf-8"))
    finally:
        if os.path.exists(probe):
            os.remove(probe)
    if got["camera_path_sha256"] != opt["camera_path_sha256"]:
        sys.exit(f"the pack's camera path is not option {opt['id']}'s; run --options again")
    print(f"   camera path {got['camera_path_sha256'][:12]}: the same {got['frames']} frames")
    record = {k: opt[k] for k in ("id", "arc_deg", "direction", "description", "label_check")}
    record |= {
        "camera_path_sha256": got["camera_path_sha256"],
        "camera_checked": "every frame of scene_move.blend, the file the plates are rendered from",
        "options_run": data["run_id"],
        "sheet": data["sheet"],
    }
    manifest.write_json(os.path.join(out, "option.json"), record)
    return scene, json.load(open(os.path.join(out, "brief.json"), encoding="utf-8"))["archetype"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--subject", help="what is in the shot, plainly (required without --shots)")
    ap.add_argument("--shots", help="shot list JSON: one pack per shot in --out/<id>")
    ap.add_argument(
        "--purpose",
        default="packshot",
        choices=list(intake.ARCHETYPE),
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
    ap.add_argument("--frames", type=int, help="exact length; wins over --seconds")
    ap.add_argument("--fps", default="24", help="24, 25, 24000/1001, ...")
    ap.add_argument("--lens", type=float, help="mm; default the archetype's lens")
    ap.add_argument("--samples", type=int, help="render samples; default from --quality")
    ap.add_argument("--subject-motion", help="what the subject does; never the camera")
    ap.add_argument("--denoise", choices=["on", "off"])
    ap.add_argument(
        "--override",
        nargs="+",
        default=[],
        choices=sorted(set(FIELDS.values())),
        help="with --shots: the command line wins over the list for these options",
    )
    ap.add_argument("--no-preflight", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--keep", default="shape, proportions, label, lighting")
    ap.add_argument("--quality", choices=list(QUALITY))
    ap.add_argument("--target", choices=["plate", "clay"], default="plate")
    ap.add_argument("--force", action="store_true", help="pack even if plate_lint fails")
    ap.add_argument(
        "--engine",
        choices=["cycles", "eevee"],
        help="eevee: seconds per plate on any GPU, iGPU included; cycles: cleaner reflections",
    )
    ap.add_argument(
        "--arc", type=float, help="orbit/pan degrees; + is counter-clockwise from above"
    )
    ap.add_argument("--allow-fast", action="store_true", help="an arc over the slow-orbit limit")
    g = ap.add_argument_group("camera options, compared before the full render")
    g.add_argument("--options", action="store_true", help="preview a short and a wide orbit, stop")
    g.add_argument("--arcs", help="degrees of each option, e.g. 20,45 (default: from the limit)")
    g.add_argument("--direction", choices=["ccw", "cw"], default="ccw", help="seen from above")
    g.add_argument("--front", default="auto", help="auto, none, +X, -X, +Y, -Y or degrees")
    g.add_argument(
        "--keep-visible",
        choices=["label"],
        help="the label must stay visible: start facing it and measure it on every option",
    )
    g.add_argument("--label-min", type=float, default=options_mod.LABEL_MIN)
    g.add_argument("--preview-edge", type=int, default=640, help="long edge of the sheet's cells")
    g.add_argument(
        "--choose",
        nargs="?",
        const="saved",
        help="pack the option with this letter from --out/options; alone: the saved choice",
    )
    a = ap.parse_args()
    explicit = {k for k in RENDER if getattr(a, k) is not None}
    for k, v in RENDER.items():
        if getattr(a, k) is None:
            setattr(a, k, v)

    option_flags(a)
    blender = blenderbin.require()
    if a.choose:
        return choose(a, blender, explicit)
    if a.shots:
        return batch(a)
    if not a.subject:
        sys.exit("--subject is required (or pass --shots)")
    if a.subject_file and not os.path.exists(a.subject_file):
        sys.exit(f"--subject-file {a.subject_file} not found")
    key, entry = pack_shot.resolve(a.move)
    carry = resolve_carry(a.model, a.carry, key)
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
    if a.options:
        return preview_options(a, key, entry, rate, n, blender)
    if a.arc is not None and key not in move_mod.ANGULAR:
        sys.exit(f"--arc works with {', '.join(sorted(move_mod.ANGULAR))}, not {key}")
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


def build_pack(a, key, entry, carry, rate, n, blender, out, shot, chosen=None):
    """Every step, into the staging folder. Returns who carries the camera. With chosen (an
    option of --options), its brief and baked scene are reused: nothing is built or baked again."""
    long_edge, samples = QUALITY[a.quality]
    samples = str(a.samples or samples)
    if chosen:
        scene, archetype = use_option(chosen, out, blender)
    else:
        scene, archetype = build_scene(a, key, entry, carry, rate, n, out, samples)
    render_pack(a, key, carry, blender, out, shot, scene, archetype, long_edge, samples)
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
        "arc_deg": chosen["option"]["arc_deg"] if chosen else a.arc,
    }
    if chosen:
        declared["option"] = {
            k: chosen["option"][k] for k in ("id", "arc_deg", "camera_path_sha256")
        } | {"options_run": chosen["data"]["run_id"]}
    data = manifest.build(out, shot, declared, rate, n)
    manifest.write_json(os.path.join(out, manifest.NAME), data)
    return data["declared"]["carried_by"]


def build_scene(a, key, entry, carry, rate, n, out, samples):
    """intake, scene and (for a baked carry) the move. Returns (scene to render, archetype)."""
    py = sys.executable
    script = lambda n: os.path.join(HERE, n)  # noqa: E731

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
                "--out",
                moved,
            ]
            + ([f"--arc={a.arc:g}"] if a.arc is not None else [])
            + (["--allow-fast"] if a.allow_fast else []),
        )
        scene = moved
    return scene, archetype


def render_pack(a, key, carry, blender, out, shot, scene, archetype, long_edge, samples):
    """Plates, guide clips (reference only) and the pack, for one scene."""
    py = sys.executable
    script = lambda n: os.path.join(HERE, n)  # noqa: E731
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


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
