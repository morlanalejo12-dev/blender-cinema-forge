#!/usr/bin/env python3
"""Director mode: build a shot in stages, choose at every gate, measure against the reference.

python3 director.py init     --dir projects/puerto --subject "a container crane" \
                             [--north "night docks, rain"] [--ref a.jpg b.jpg] [--purpose establishing]
python3 director.py blockout --dir projects/puerto            # 4 compositions in grey + sheet
python3 director.py pick     --dir projects/puerto --stage blockout --choice B --why "scale"
python3 director.py looks    --dir projects/puerto [--looks sodium_night,blue_hour,...]
python3 director.py pick     --dir projects/puerto --stage looks --choice sodium_night --why "..."
python3 director.py build    --dir projects/puerto [--subject-file crane.glb --credit "..."]
python3 director.py pick     --dir projects/puerto --stage build --choice final --why "matches"
python3 director.py animate  --dir projects/puerto --rig vehicle --path pass_by   # optional
python3 director.py pick     --dir projects/puerto --stage animate --choice normal --why "..."
python3 director.py deliver  --dir projects/puerto --move orbit --model higgsfield
                             (after animate: --move baked --model reference, or --film)
python3 director.py status   --dir projects/puerto

Stages: reference -> blockout -> looks -> build -> [animate] -> deliver (project.py). Cheap first: blockout
and looks render small (640 px, few samples) on the proxy subject; the real model enters at
build, onto the chosen composition and look. Every candidate gets a critic score (critic.py),
every stage a contact sheet to choose from; nothing advances without a pick and its reason.
animate (optional) bakes physical motion in variants (calm, normal, aggressive) with a grey
preview clip and sound designed from the motion, so the timing is chosen before any render.
`skip` passes a stage on purpose, `pivot` records a change of plan (swap the hero, keep the rest).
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
import asset_swap  # noqa: E402
import blockout as blockout_mod  # noqa: E402
import contact_sheet  # noqa: E402
import critic  # noqa: E402
import lookdev  # noqa: E402
import motion  # noqa: E402
import project as proj  # noqa: E402
import reference as reference_mod  # noqa: E402
import sound  # noqa: E402

PY = sys.executable


def script(name: str) -> str:
    return os.path.join(HERE, name)


def run(name: str, cmd: list[str], verbose: bool = False) -> str:
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    out = p.stdout + p.stderr
    if p.returncode:
        tail = "\n".join(out.strip().splitlines()[-15:])
        raise SystemExit(f"{name} failed:\n{tail}")
    if verbose:
        print(out.strip())
    return out


def render(blend: str, out: str, target: str, long_edge: int, samples: int, aspect: str) -> dict:
    """still.py on a variant: start_0001.png and mask_0001.png in `out`."""
    import blenderbin

    run(
        f"render {os.path.basename(blend)}",
        [
            blenderbin.require(),
            "-b",
            blend,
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
            target,
            "--aspect",
            aspect,
            "--long-edge",
            long_edge,
            "--samples",
            samples,
            "--mask",
        ],
    )
    meta = json.load(open(os.path.join(out, "still.json"), encoding="utf-8"))
    return {
        "image": os.path.join(out, meta["files"]["start"]),
        "mask": os.path.join(out, meta["files"]["mask"]),
    }


def reference_of(p: dict, d: str) -> dict | None:
    path = os.path.join(d, "ref", "reference.json")
    if not os.path.exists(path):
        return None
    ref = json.load(open(path, encoding="utf-8"))
    return ref if ref.get("images") else None


def aspect_of(d: str) -> str:
    try:
        return json.load(open(os.path.join(d, "brief.json"), encoding="utf-8"))["aspect"]
    except (OSError, KeyError, ValueError):
        return "16:9"


def show(stage: str, cands: list[dict], sheet: str, d: str) -> None:
    print(f"{stage}: {len(cands)} candidates -> {sheet}")
    for c in cands:
        print(f"  {c['id']:<15} {c.get('label', '')}  [{critic.line(c['critic'])}]")
        for n in c["critic"]["notes"][:2]:
            print(f"      - {n}")
    rated = [c for c in cands if c["critic"].get("generic") is not None]
    if rated:
        best = min(rated, key=lambda c: c["critic"]["generic"] - c["critic"].get("ref_match", 0))
        print(f"critic favourite: {best['id']} (a measurement, not the decision)")
    print(
        f"next: look at the sheet, then director.py pick --dir {d} --stage {stage} "
        f"--choice {'|'.join(c['id'] for c in cands)} --why '...'"
    )


# ---------------------------------------------------------------- stages


def cmd_init(a):
    d = os.path.abspath(a.dir)
    if os.path.exists(proj.path(d)) and not a.force:
        sys.exit(f"{proj.path(d)} exists: use status, or --force to start over")
    os.makedirs(os.path.join(d, "versions"), exist_ok=True)
    brief = os.path.join(d, "brief.json")
    run(
        "intake",
        [PY, script("intake.py"), "--from-flags", "--out", brief, "--subject", a.subject]
        + ["--purpose", a.purpose, "--aspect", a.aspect],
    )
    archetype = a.archetype or json.load(open(brief, encoding="utf-8"))["archetype"]
    base = os.path.join(d, "versions", "base.blend")
    run(
        "base scene",
        [PY, script("build_scene.py"), "--archetype", archetype, "--brief", brief]
        + ["--out", base, "--samples", "64"],
    )
    p = proj.new(
        d,
        a.subject,
        a.north,
        archetype=archetype,
        base_blend=base,
        subject_file=os.path.abspath(a.subject_file) if a.subject_file else None,
        subject_generated=a.generated,
        credit=a.credit,
    )
    proj.log(p, "reference", "init", f"{archetype}, proxy subject until build")
    proj.save(d, p)
    print(f"project {p['id']}: {a.subject} ({archetype}), base scene {base}")
    if a.ref or a.north:
        do_reference(d, p, a.ref or [], a.north)
    else:
        print("\n".join(proj.status_lines(p, d)))


def do_reference(d: str, p: dict, refs: list[str], north: str) -> None:
    data = reference_mod.build(os.path.join(d, "ref"), refs, north)
    p["north"] = north or p.get("north", "")
    proj.set_candidates(
        p,
        "reference",
        [{"id": "R", "image": data.get("sheet"), "label": north or "reference images"}],
        data.get("sheet"),
    )
    proj.pick(p, "reference", "R", "given by the person")
    p["stages"]["reference"]["looks"] = data["looks"]
    proj.save(d, p)
    print("\n".join(reference_mod.summary(data)))
    print(f"next: {proj.next_step(p, d)}")


def cmd_reference(a):
    d = os.path.abspath(a.dir)
    do_reference(d, proj.load(d), a.ref or [], a.north)


def cmd_blockout(a):
    d = os.path.abspath(a.dir)
    p = proj.load(d)
    proj.require(p, "blockout")
    base = p["base_blend"]
    aspect = aspect_of(d)
    cands = []
    for cid in a.comps:
        blend = os.path.join(d, "blockout", f"{cid}.blend")
        run(
            f"blockout {cid}",
            [PY, script("blockout.py"), "--scene", base, "--comp", cid, "--out", blend],
        )
        files = render(
            blend, os.path.join(d, "blockout", cid), "clay", a.long_edge, a.samples, aspect
        )
        c = critic.critique(files["image"], files["mask"], composition_only=True)
        cands.append(
            {"id": cid, "label": blockout_mod.describe(cid), "blend": blend, **files, "critic": c}
        )
    sheet = contact_sheet.build(
        [c["image"] for c in cands],
        os.path.join(d, "blockout", "sheet.jpg"),
        [f"{c['label'].split(':')[0]}" for c in cands],
    )["sheet"]
    proj.set_candidates(p, "blockout", cands, sheet)
    proj.save(d, p)
    show("blockout", cands, sheet, d)


def cmd_looks(a):
    d = os.path.abspath(a.dir)
    p = proj.load(d)
    proj.require(p, "looks")
    src = proj.latest_blend(p, "looks")
    ref = reference_of(p, d)
    if a.looks:
        names = [x.strip() for x in a.looks.split(",") if x.strip()]
    else:
        sug = p["stages"]["reference"].get("looks") or lookdev.suggest(p.get("north", ""), ref, 4)
        names = [s["name"] for s in sug]
    for n in names:
        lookdev.load(n)  # fail before any render
    aspect = aspect_of(d)
    cands = []
    for n in names:
        blend = os.path.join(d, "looks", f"{n}.blend")
        run(f"look {n}", [PY, script("lookdev.py"), "--scene", src, "--look", n, "--out", blend])
        files = render(blend, os.path.join(d, "looks", n), "plate", a.long_edge, a.samples, aspect)
        c = critic.critique(files["image"], files["mask"], ref)
        cands.append(
            {
                "id": n,
                "label": lookdev.load(n).get("use_when", ""),
                "blend": blend,
                **files,
                "critic": c,
            }
        )
    sheet = contact_sheet.build(
        [c["image"] for c in cands],
        os.path.join(d, "looks", "sheet.jpg"),
        [f"{c['id']} {c['critic']['generic']:.2f}" for c in cands],
    )["sheet"]
    proj.set_candidates(p, "looks", cands, sheet)
    proj.save(d, p)
    show("looks", cands, sheet, d)


def cmd_build(a):
    d = os.path.abspath(a.dir)
    p = proj.load(d)
    proj.require(p, "build")
    src = proj.latest_blend(p, "build")
    model = os.path.abspath(a.subject_file) if a.subject_file else p.get("subject_file")
    generated = a.generated or p.get("subject_generated", False)
    out_blend = os.path.join(d, "build", "scene.blend")
    os.makedirs(os.path.dirname(out_blend), exist_ok=True)
    if model:
        cmd = [PY, script("asset_swap.py"), "--scene", src, "--model", model, "--out", out_blend]
        if a.credit or p.get("credit"):
            cmd += ["--credit", a.credit or p["credit"]]
        if generated:
            cmd.append("--generated")
        for ln in run("asset swap", cmd).strip().splitlines():
            if ln.startswith(("[swap]", "WARN", "credits")):
                print(ln)
    else:
        shutil.copyfile(src, out_blend)
        print("no --subject-file: the proxy stays (fine for a plate; say so if it is the hero)")
    files = render(
        out_blend, os.path.join(d, "build", "plate"), "plate", a.long_edge, a.samples, aspect_of(d)
    )
    ref = reference_of(p, d)
    c = critic.critique(files["image"], files["mask"], ref)
    cov = c.get("subject", {}).get("coverage", 0)
    if model and generated and cov > asset_swap.GENERATED_HERO_MAX:
        c["notes"].insert(
            0,
            f"a generated mesh fills {cov:.0%} of the frame (hero): use a library or scanned model, "
            "or pull it back, blur it or move it into the midground",
        )
    left = (
        os.path.join(d, "ref", ref["images"][0])
        if ref
        else proj.picked(p, "looks")["image"]
        if proj.picked(p, "looks")
        else files["image"]
    )
    compare = contact_sheet.side_by_side(
        left,
        files["image"],
        os.path.join(d, "build", "compare.jpg"),
        ("reference" if ref else "chosen look", "build"),
    )["sheet"]
    cand = {
        "id": "final",
        "label": "build",
        "blend": out_blend,
        **files,
        "critic": c,
        "compare": compare,
    }
    proj.set_candidates(p, "build", [cand], compare, model=model)
    proj.save(d, p)
    show("build", [cand], compare, d)


def frame_at(clip: str, seconds: float, out: str) -> str:
    run("frame", ["ffmpeg", "-v", "error", "-y", "-ss", f"{seconds:.3f}", "-i", clip,
                  "-frames:v", "1", out])  # fmt: skip
    return out


def real_kmh(summary: dict) -> float:
    """Top speed as the real-size subject would do it (the motion is in body lengths)."""
    return summary["top_speed"] * sound.real_scale(summary["rig"], summary.get("size")) * 3.6


def cmd_animate(a):
    """Variants of one motion: each gets a grey guide clip, sound from the motion and a preview."""
    import blenderbin

    d = os.path.abspath(a.dir)
    p = proj.load(d)
    proj.require(p, "animate")
    src = proj.latest_blend(p, "animate")
    variants = [v.strip() for v in a.variants.split(",") if v.strip()]
    bad = [v for v in variants if v not in motion.VARIANTS]
    if bad:
        raise SystemExit(f"unknown variant(s) {bad}; variants: {', '.join(motion.VARIANTS)}")
    cands = []
    for v in variants:
        vd = os.path.join(d, "animate", v)
        blend = os.path.join(vd, "scene.blend")
        cmd = [PY, script("animate.py"), "--scene", src, "--rig", a.rig, "--variant", v,
               "--camera", a.camera, "--shake", a.shake, f"--forward={a.forward}", "--out", blend]  # fmt: skip
        cmd += ["--waypoints", a.waypoints] if a.waypoints else ["--path", a.path]
        if a.seconds:
            cmd += ["--seconds", f"{a.seconds:g}"]
        print(
            next(
                (ln for ln in run(f"animate {v}", cmd).splitlines() if ln.startswith("[animate]")),
                v,
            )
        )
        run(
            f"guide {v}",
            [blenderbin.require(), "-b", blend, "--python-exit-code", "1", "-P", script("guide.py"),
             "--", "--out", vd, "--aspect", aspect_of(d), "--long-edge", a.long_edge],
        )  # fmt: skip
        motion_json = os.path.splitext(blend)[0] + ".motion.json"
        m = json.load(open(motion_json, encoding="utf-8"))
        cmd = [PY, script("sound.py"), "--motion", motion_json, "--out", os.path.join(vd, "sound.wav"),
               "--video", os.path.join(vd, "guide.mp4"), "--mux", os.path.join(vd, "preview.mp4")]  # fmt: skip
        for flag in ("engine", "ambience"):
            if getattr(a, flag):
                cmd += [f"--{flag}", os.path.abspath(getattr(a, flag))]
        run(f"sound {v}", cmd)
        sm = m["summary"]
        image = frame_at(
            os.path.join(vd, "guide.mp4"),
            (sm["closest_frame"] - 1) / sm["fps"],
            os.path.join(vd, "closest.png"),
        )
        cands.append(
            {
                "id": v,
                "label": f"{v}: top {real_kmh(sm):.0f} km/h, {sm['frames'] / sm['fps']:.1f} s",
                "blend": blend,
                "image": image,
                "preview": os.path.join(vd, "preview.mp4"),
                "sound": os.path.join(vd, "sound.wav"),
                "motion": sm,
            }
        )
    sheet = contact_sheet.build(
        [c["image"] for c in cands],
        os.path.join(d, "animate", "sheet.jpg"),
        [c["label"] for c in cands],
        cols=min(3, len(cands)),
    )["sheet"]
    proj.set_candidates(p, "animate", cands, sheet, rig=a.rig, path=a.waypoints or a.path)
    proj.save(d, p)
    print(f"animate: {len(cands)} variants -> {sheet} (closest approach of each)")
    for c in cands:
        print(f"  {c['id']:<11} {c['label']}  -> watch {c['preview']}")
    print("watch the previews (with sound): timing is the choice here, not light")
    print(f"next: {proj.next_step(p, d)}")


FILM_QUALITY = {"draft": (50, 16), "final": (100, 128)}  # resolution percent, samples


def deliver_film(a, d, p, src, animated):
    """The animation itself, rendered and encoded with the sound designed from its motion."""
    import blenderbin

    name = f"{p['id']}_{animated['id']}" if animated else p["id"]
    out = os.path.join(d, "deliver", "film")
    frames = os.path.join(out, "frames")
    percent, samples = FILM_QUALITY[a.quality]
    run(
        "render",
        [blenderbin.require(), "-b", src, "--python-exit-code", "1", "-P", script("render_sequence.py"),
         "--", "--out", frames, "--shot", name, "--percent", percent, "--samples", samples],
    )  # fmt: skip
    fps = round(animated["motion"]["fps"]) if animated else 24
    cmd = [PY, script("encode_delivery.py"), "--frames", frames, "--out", out, "--name", name,
           "--fps", fps]  # fmt: skip
    if animated and os.path.exists(animated.get("sound", "")):
        cmd += ["--audio", animated["sound"]]
    if a.quality == "draft":
        cmd.append("--animatic")  # one mp4; final adds the ProRes master and webm
    run("encode", cmd)
    st = p["stages"]["deliver"]
    st.setdefault("films", []).append(os.path.join(out, f"{name}.mp4"))
    st["done"] = True
    p["stage"] = "deliver"
    proj.log(p, "deliver", "film", out, quality=a.quality)
    proj.save(d, p)
    print(f"film -> {os.path.join(out, name + '.mp4')} ({a.quality}: {percent}% at {samples} samples"
          f"{', with sound' if animated else ''})")  # fmt: skip


def cmd_deliver(a):
    d = os.path.abspath(a.dir)
    p = proj.load(d)
    proj.require(p, "deliver")
    src = proj.latest_blend(p, "deliver")
    animated = proj.picked(p, "animate")
    if a.move is None:
        a.move = "baked" if animated else "static"
    if a.model is None:
        a.model = "reference" if animated else "higgsfield"
    if a.film:
        return deliver_film(a, d, p, src, animated)
    out = os.path.join(d, "deliver", f"{a.move}_{a.model}")
    cmd = [PY, script("forge.py"), "--scene", src, "--subject", p["subject"], "--move", a.move]
    cmd += ["--model", a.model, "--out", out, "--aspect", aspect_of(d), "--quality", a.quality]
    cmd += ["--seconds", f"{a.seconds:g}"]
    if a.force:
        cmd.append("--force")
    print(run("deliver", cmd).strip())
    st = p["stages"]["deliver"]
    st.setdefault("packs", []).append(out)
    st["done"] = True
    p["stage"] = "deliver"
    proj.log(p, "deliver", "pack", out, move=a.move, model=a.model)
    proj.save(d, p)


def cmd_pick(a):
    d = os.path.abspath(a.dir)
    p = proj.load(d)
    c = proj.pick(p, a.stage, a.choice, a.why)
    proj.save(d, p)
    print(f"{a.stage}: picked {c['id']} ({a.why})")
    print(f"next: {proj.next_step(p, d)}")


def cmd_skip(a):
    d = os.path.abspath(a.dir)
    p = proj.load(d)
    proj.skip(p, a.stage, a.why)
    proj.save(d, p)
    print(f"{a.stage}: skipped ({a.why})")
    print(f"next: {proj.next_step(p, d)}")


def cmd_pivot(a):
    d = os.path.abspath(a.dir)
    p = proj.load(d)
    proj.pivot(p, a.what, a.why)
    if a.subject_file:
        p["subject_file"] = os.path.abspath(a.subject_file)
        p["subject_generated"] = a.generated
    proj.save(d, p)
    print(f"pivot recorded: {a.what} ({a.why}); composition, look and camera are kept")


def cmd_status(a):
    d = os.path.abspath(a.dir)
    print("\n".join(proj.status_lines(proj.load(d), d)))


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_):
        s = sub.add_parser(name, help=help_)
        s.add_argument("--dir", required=True, help="project folder")
        s.set_defaults(fn=fn)
        return s

    s = add("init", cmd_init, "new project: brief, base scene, optional reference")
    s.add_argument("--subject", required=True)
    s.add_argument("--north", default="", help="one sentence: what it should feel like")
    s.add_argument("--ref", nargs="*", help="reference images (stay local)")
    s.add_argument(
        "--purpose",
        default="hero",
        choices=["packshot", "hero", "establishing", "character", "abstract"],
    )
    s.add_argument("--archetype", help="override the archetype the purpose picks")
    s.add_argument("--aspect", default="16:9")
    s.add_argument("--subject-file", help="your model; used from the build stage on")
    s.add_argument("--generated", action="store_true", help="the model came from a 3D generator")
    s.add_argument("--credit", help="author, licence and URL of the model")
    s.add_argument("--force", action="store_true")

    s = add("reference", cmd_reference, "set or change the reference")
    s.add_argument("--ref", nargs="*")
    s.add_argument("--north", default="")

    s = add("blockout", cmd_blockout, "compositions in grey")
    s.add_argument("--comps", nargs="+", default=list(blockout_mod.COMPOSITIONS))
    s.add_argument("--long-edge", type=int, default=640)
    s.add_argument("--samples", type=int, default=16)

    s = add("looks", cmd_looks, "looks on the chosen composition")
    s.add_argument("--looks", help="comma-separated; default: suggested from the reference")
    s.add_argument("--long-edge", type=int, default=640)
    s.add_argument("--samples", type=int, default=32)

    s = add("build", cmd_build, "the real subject in the chosen look")
    s.add_argument("--subject-file")
    s.add_argument("--generated", action="store_true")
    s.add_argument("--credit")
    s.add_argument("--long-edge", type=int, default=1280)
    s.add_argument("--samples", type=int, default=64)

    s = add("animate", cmd_animate, "optional: physical motion in variants, with sound")
    s.add_argument("--rig", choices=list(motion.RIGS), default="vehicle")
    s.add_argument("--path", choices=motion.PATHS, default="pass_by")
    s.add_argument("--waypoints", help="x,y,z;x,y,z;... instead of --path")
    s.add_argument("--variants", default="calm,normal,aggressive")
    s.add_argument("--camera", choices=["keep", "track", "chase"], default="keep")
    s.add_argument("--shake", choices=list(motion.SHAKE), default="handheld")
    s.add_argument("--forward", choices=list(motion.FORWARD), default="-y")
    s.add_argument("--seconds", type=float)
    s.add_argument("--engine", help="a loop of the source sound (CC0 recording)")
    s.add_argument("--ambience", help="a bed under everything")
    s.add_argument("--long-edge", type=int, default=640)

    s = add("deliver", cmd_deliver, "pack for a video model (forge), or --film")
    s.add_argument("--move", help="default: baked after animate, else static")
    s.add_argument("--model", help="default: reference after animate, else higgsfield")
    s.add_argument(
        "--film", action="store_true", help="render the animation itself, with its sound"
    )
    s.add_argument("--seconds", type=float, default=5.0)
    s.add_argument("--quality", choices=["draft", "final"], default="draft")
    s.add_argument("--force", action="store_true", help="pack even if plate_lint fails")

    s = add("pick", cmd_pick, "choose a candidate (and say why)")
    s.add_argument("--stage", required=True, choices=proj.STAGES)
    s.add_argument("--choice", required=True)
    s.add_argument("--why", required=True)

    s = add("skip", cmd_skip, "pass a stage on purpose")
    s.add_argument("--stage", required=True, choices=proj.STAGES)
    s.add_argument("--why", required=True)

    s = add("pivot", cmd_pivot, "record a change of plan (e.g. swap the hero)")
    s.add_argument("--what", required=True)
    s.add_argument("--why", required=True)
    s.add_argument("--subject-file")
    s.add_argument("--generated", action="store_true")

    add("status", cmd_status, "where the project is and what to run next")
    return ap


def main():
    a = parser().parse_args()
    try:
        a.fn(a)
    except proj.GateError as e:
        sys.exit(f"gate: {e}")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
