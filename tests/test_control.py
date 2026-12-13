"""Reliable packs, shot manifest, video comparison, A/B report. No Blender, no network."""

import csv
import hashlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import threading
from fractions import Fraction

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".claude/skills/blender-cinema/scripts"
sys.path.insert(0, str(SCRIPTS))

import ab  # noqa: E402
import compare  # noqa: E402
import demo_compare  # noqa: E402
import doctor  # noqa: E402
import encode_delivery  # noqa: E402
import fetch_asset  # noqa: E402
import forge  # noqa: E402
import guide  # noqa: E402
import guide_check  # noqa: E402
import intake  # noqa: E402
import manifest  # noqa: E402
import move  # noqa: E402
import pack_shot  # noqa: E402
import plan  # noqa: E402
import timing  # noqa: E402
import videoio  # noqa: E402
import workdir  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")

# ---------------------------------------------------------------- time


def test_rates_are_exact():
    assert timing.parse_fps(24) == 24 and timing.parse_fps("24000/1001") == Fraction(24000, 1001)
    assert timing.parse_fps(23.976) == Fraction(24000, 1001)
    assert timing.parse_fps(29.97) == Fraction(30000, 1001)
    assert timing.parse_fps(23) == 23  # an old integer input stays what it was
    for bad in (True, "x", 0, "24/0", None):
        with pytest.raises(SystemExit):
            timing.parse_fps(bad)


def test_one_frame_count_everywhere():
    assert timing.frames(5, 24) == 120 and timing.seconds(120, 24) == 5
    assert timing.frames(5.005, "24000/1001") == 120
    for rate in (24, 25, "24000/1001", "30000/1001", "60000/1001"):
        fps, base = timing.blender_rate(rate)
        import struct

        stored = struct.unpack("f", struct.pack("f", base))[0]  # Blender keeps 32 bits
        assert timing.from_blender(fps, stored) == timing.parse_fps(rate)
    assert move.plan("dolly_in", 5, 24, 36, 50)[0] == 120


def test_limits_are_separate():
    assert timing.EDIT_SHOT_MAX_S < timing.SHOT_MAX_S < timing.SEQUENCE_MAX_S
    timing.check_shot(30 * 24, 24)
    with pytest.raises(SystemExit, match="one shot lasts"):
        timing.check_shot(31 * 24, 24)
    assert timing.provider_limits("reference") == (2, 15)
    assert timing.provider_limits("kling") is None  # nothing documented, nothing invented
    assert "outside" in timing.provider_note("reference", 20 * 24, 24)


def test_booleans_are_not_durations():
    with pytest.raises(SystemExit, match="seconds"):
        timing.frames(True, 24)
    with pytest.raises(SystemExit, match="not a number of seconds"):
        intake.build({"subject": "a car", "duration_s": True})
    brief = intake.build({"subject": "a car"}) | {"duration_s": True}
    assert any("duration_s" in e for e in intake.validate(brief))
    shot = {"id": "S010", "duration_frames": True, "description": "x"}
    with pytest.raises(SystemExit, match="whole number"):
        forge.shot_args(shot, {}, {"model": "kling"}, "out")
    errs = plan.lint({"project": {"fps": 24}, "shots": [shot | {"camera_move": "orbit"}]})
    assert any("whole number" in e for e in errs)


@needs_ffmpeg
@pytest.mark.parametrize("rate,n", [("24", 120), ("24000/1001", 48)])
def test_exported_video_keeps_rate_and_count(tmp_path, rate, n):
    folder = tmp_path / "f"
    folder.mkdir()
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=64x36:r=25", "-frames:v", str(n),
         str(folder / "S_%04d.png")], check=True)  # fmt: skip
    cmd = [sys.executable, str(SCRIPTS / "encode_delivery.py"), "--frames", str(folder)]
    cmd += ["--out", str(tmp_path), "--name", "v", "--animatic", "--fps", rate]
    subprocess.run(cmd, check=True, capture_output=True)
    v = videoio.probe(str(tmp_path / "v.mp4"))
    assert v["frames"] == n and timing.parse_fps(v["fps"]) == timing.parse_fps(rate)
    if rate == "24":
        assert v["times"][-1] + 1 / 24 == pytest.approx(5.0, abs=1e-3)
    qc = [sys.executable, str(SCRIPTS / "qc_report.py"), "--video", str(tmp_path / "v.mp4")]
    assert (
        "fps:"
        not in subprocess.run([*qc, "--expect-fps", rate], capture_output=True, text=True).stdout
    )


# ---------------------------------------------------------------- carry, moves, packs


def test_explicit_carry_that_cannot_work_fails_with_a_valid_one():
    for model in ("higgsfield", "kling", "generic"):
        with pytest.raises(SystemExit, match="--model reference --carry guide"):
            forge.resolve_carry(model, "guide", "orbit")
        with pytest.raises(SystemExit, match="--carry preset"):
            forge.resolve_carry(model, "pair", "fpv")
        for same in ("static", "camera_turntable", "subject_turntable"):
            with pytest.raises(SystemExit, match="same image"):
                forge.resolve_carry(model, "pair", same)
            assert forge.resolve_carry(model, None, same) == "preset"
        assert forge.resolve_carry(model, "pair", "orbit") == "pair"
    with pytest.raises(SystemExit, match="--model reference --carry guide"):
        forge.resolve_carry("reference", "preset", "orbit")


def test_turntable_is_two_orders():
    cam, target = (0.0, -4.0, 1.0), (0.0, 0.0, 1.0)
    for old in ("turntable", "camera_turntable"):  # old scenes bake the same path
        assert move.pose(old, 0.5, cam, target, 50)[0][1] == pytest.approx(4.0)
    assert move.pose("subject_turntable", 0.5, cam, target, 50) == (cam, None, 50)
    assert move.subject_turn(0.5) == 180 and move.subject_turn(0) == 0
    with pytest.raises(SystemExit, match="camera_turntable.*subject_turntable"):
        pack_shot.resolve("turntable")
    assert pack_shot.resolve("subject_turntable")[1]["moves"] == "subject"


def make_pack(folder, move_name, model, extra=()):
    folder.mkdir(exist_ok=True)
    files = {"start": "start_0001.png"}
    if "end" in extra:
        files["end"] = "end_0048.png"
    for f in files.values():
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720",
             "-frames:v", "1", str(folder / f)], check=True)  # fmt: skip
    meta = {"shot": "S", "target": "plate", "aspect": "16:9", "resolution": [1280, 720],
            "lens_mm": 50, "files": files, "move": None}  # fmt: skip
    (folder / "still.json").write_text(json.dumps(meta))
    if model == "reference":
        (folder / "guide.json").write_text(
            json.dumps({"seconds": 2, "fps": 24, "files": {"guide": "guide.mp4"}})
        )
    cmd = [
        sys.executable,
        str(SCRIPTS / "pack_shot.py"),
        "--dir",
        str(folder),
        "--subject",
        "a cup",
    ]
    cmd += ["--model", model, "--force"] + (["--move", move_name] if move_name else [])
    cmd += [x for x in extra if x != "end"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return p.stdout, {
        f.name: f.read_text(encoding="utf-8") for f in folder.glob("*.*") if f.suffix != ".png"
    }


@needs_ffmpeg
def test_prompt_only_move_says_the_prompt_carries_it(tmp_path):
    out, files = make_pack(tmp_path / "p", "parallax_slide", "higgsfield")
    assert files["preset.txt"].strip() == "none"
    assert "carried by the prompt" in out and "carried by the prompt" in files["README.md"]
    assert json.loads(files["pack.json"])["carried_by"] == "the prompt"
    assert "slides sideways" in files["prompt.txt"]


@needs_ffmpeg
def test_subject_turn_never_moves_the_camera(tmp_path):
    for model in ("higgsfield", "kling", "generic", "reference"):
        _, files = make_pack(
            tmp_path / model, "subject_turntable", model, ("--subject-motion", "steam rises")
        )
        assert "The camera is locked." in files["prompt.txt"], model
        assert "Subject motion:" in files["prompt.txt"] and "steam rises" in files["prompt.txt"]
        assert "orbit" not in files["prompt.txt"]
    _, files = make_pack(tmp_path / "c", "camera_turntable", "generic")
    assert "camera travels a full circle" in files["prompt.txt"]


@needs_ffmpeg
def test_pair_never_gets_a_second_move(tmp_path):
    _, files = make_pack(tmp_path / "p", "pan_left", "higgsfield", ("end",))
    assert files["preset.txt"].strip() == "Static" and "pans" not in files["prompt.txt"]


def test_kling_config_is_checked_under_python_O(tmp_path):
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]); import pack_shot as p\n"
        "base = dict.fromkeys(('horizontal','vertical'), 0)\n"
        "for c in ({'horizontal': 99}, {'horizontal': 5, 'vertical': 5}, {}, {'horizontal': True}):\n"
        "    try: p.check_camera_config({**base, **c}, (-10, 10))\n"
        "    except SystemExit: continue\n"
        "    raise RuntimeError(str(c))\n"
        "p.check_camera_config({**base, 'horizontal': -5}, (-10, 10))\n"
    )
    subprocess.run([sys.executable, "-O", "-c", code, str(SCRIPTS)], check=True)


# ---------------------------------------------------------------- shot list


def args_of(shot, project=None, base=None, **kw):
    shot = {"id": "S010", "duration_frames": 48, "description": "x"} | shot
    args = forge.shot_args(shot, project or {}, {"model": "kling"} | (base or {}), "out", **kw)
    return dict(zip(args[::2], args[1::2], strict=True))


def test_precedence_shot_project_cli():
    base = {"keep": "cli", "target": "plate", "engine": "cycles", "samples": 8}
    project = {"keep": "project", "engine": "BLENDER_EEVEE", "fps": "24000/1001", "aspect": "4:5"}
    kv = args_of({"keep": "shot", "target": "clay", "lens": 35, "samples": 64}, project, base)
    assert kv["--keep"] == "shot" and kv["--target"] == "clay" and kv["--engine"] == "eevee"
    assert kv["--lens"] == "35" and kv["--samples"] == "64" and kv["--aspect"] == "4:5"
    assert kv["--frames"] == "48" and kv["--fps"] == "24000/1001"
    assert args_of({}, project, base)["--keep"] == "project"
    assert args_of({}, {}, base)["--keep"] == "cli"
    kv = args_of(
        {"engine": "CYCLES", "samples": 256},
        {},
        {"engine": "eevee", "samples": 8},
        override=["engine", "samples"],
    )
    assert kv["--engine"] == "eevee" and kv["--samples"] == "8"


def test_relative_paths_and_unused_fields(tmp_path):
    project = {"_path": str(tmp_path / "list.json")}
    got = args_of({"subject_file": "m.glb"}, project)["--subject-file"]
    assert pathlib.Path(got) == tmp_path / "m.glb"
    got = args_of({}, project, {"subject_file": "m.glb"})["--subject-file"]
    assert pathlib.Path(got) == pathlib.Path.cwd() / "m.glb"
    assert forge.unused_fields({"id": "S010", "dialogue": "hi", "lens": 5}, {"references": []}) == [
        "dialogue",
        "references",
    ]


def test_every_schema_field_is_applied_planning_or_reported():
    s = json.loads((SCRIPTS.parent / "assets/shotlist.schema.json").read_text(encoding="utf-8"))
    shot = set(s["properties"]["shots"]["items"]["properties"])
    project = set(s["properties"]["project"]["properties"])
    reported = set(forge.unused_fields(dict.fromkeys(shot), dict.fromkeys(project)))
    assert reported == {"dialogue", "assets", "references"}
    parser_flags = set(forge.FIELDS) | forge.PLANNING
    assert (shot | project) - reported <= parser_flags


def test_bad_list_fails_before_any_render(tmp_path, monkeypatch):
    shots = [
        {"id": "S010", "duration_frames": 48, "description": "x", "camera_move": "orbit"},
        {
            "id": "S020",
            "duration_frames": 48,
            "description": "x",
            "camera_move": "orbit",
            "carry": "guide",
        },
    ]
    path = tmp_path / "l.json"
    path.write_text(json.dumps({"project": {}, "shots": shots}))
    monkeypatch.setattr(
        sys,
        "argv",
        ["forge.py", "--shots", str(path), "--model", "kling", "--out", str(tmp_path / "o")],
    )
    monkeypatch.setattr(forge.blenderbin, "require", lambda: "blender")
    with pytest.raises(SystemExit, match="--carry guide does not work with --model kling"):
        forge.main()
    assert not (tmp_path / "o").exists()


# ---------------------------------------------------------------- output folders


def fill(folder, files):
    folder.mkdir(exist_ok=True)
    for name, text in files.items():
        (folder / name).write_text(text)


def with_manifest(folder):
    data = {"files": manifest.fingerprint(str(folder))}
    (folder / manifest.NAME).write_text(json.dumps(data))


def test_publish_leaves_no_old_profile_and_keeps_operator_files(tmp_path):
    out, stage = tmp_path / "S010", tmp_path / "stage"
    fill(out, {"guide.mp4": "old", "prompt.txt": "old", "README.md": "old"})
    with_manifest(out)
    (out / "notes.docx").write_text("mine")
    (out / "prompt.txt").write_text("edited by hand")
    (out / "kling.json").write_text("mine too")
    fill(stage, {"prompt.txt": "new", "kling.json": "new", manifest.NAME: "{}"})
    kept = workdir.publish(str(stage), str(out))
    names = {p.name for p in out.iterdir()}
    assert "guide.mp4" not in names and (out / "prompt.txt").read_text() == "new"
    assert (out / "notes.docx").read_text() == "mine"
    assert sorted(kept) == ["kling.operator.json", "prompt.operator.txt"]
    assert (out / "prompt.operator.txt").read_text() == "edited by hand"
    assert (out / workdir.PREVIOUS / "guide.mp4").read_text() == "old"


def test_publish_undoes_everything_when_a_move_fails(tmp_path, monkeypatch):
    out, stage = tmp_path / "S010", tmp_path / "stage"
    fill(out, {"a.txt": "old", "b.txt": "old"})
    with_manifest(out)
    fill(stage, {"a.txt": "new", "b.txt": "new"})
    real, calls = os.replace, []

    def flaky(src, dst):
        calls.append(dst)
        if pathlib.Path(src).parent == stage and pathlib.Path(src).name == "b.txt":
            raise PermissionError("in use")
        real(src, dst)

    monkeypatch.setattr(workdir.os, "replace", flaky)
    with pytest.raises(PermissionError):
        workdir.publish(str(stage), str(out))
    assert (out / "a.txt").read_text() == "old" and (out / "b.txt").read_text() == "old"


def test_old_pack_without_manifest_is_recognised(tmp_path):
    out = tmp_path / "S010"
    fill(out, {"still.json": "{}", "end_0048.png": "x", "mine.txt": "x"})
    assert set(workdir.owned(str(out))) == {"still.json", "end_0048.png"}
    other = tmp_path / "photos"
    fill(other, {"README.md": "mine", "start_0001.png": "mine"})
    assert workdir.owned(str(other)) == {}


def test_second_run_to_the_same_folder_is_rejected(tmp_path):
    out = str(tmp_path / "con espacio")
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]); import workdir\n"
        "with workdir.lock(sys.argv[2]):\n  print('in', flush=True); sys.stdin.readline()\n"
    )
    first = subprocess.Popen(
        [sys.executable, "-c", code, str(SCRIPTS), out],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert first.stdout.readline().strip() == "in"
    p = subprocess.run(
        [sys.executable, "-c", code, str(SCRIPTS), out], capture_output=True, text=True, input="\n"
    )
    assert p.returncode != 0 and "another forge run" in p.stderr
    first.kill()  # a crash frees the lock
    first.wait()
    p = subprocess.run(
        [sys.executable, "-c", code, str(SCRIPTS), out], capture_output=True, text=True, input="\n"
    )
    assert p.returncode == 0


def test_failed_run_keeps_the_valid_pack(tmp_path, monkeypatch):
    out = tmp_path / "S010"
    fill(out, {"prompt.txt": "good"})
    with_manifest(out)

    def breaks(a, key, entry, carry, rate, n, blender, stage, shot):
        pathlib.Path(stage, "prompt.txt").write_text("half")
        raise SystemExit("forge stopped at plates")

    monkeypatch.setattr(forge, "build_pack", breaks)
    monkeypatch.setattr(forge.blenderbin, "require", lambda: "blender")
    monkeypatch.setattr(
        sys, "argv", ["forge.py", "--subject", "x", "--out", str(out), "--no-preflight"]
    )
    with pytest.raises(SystemExit, match="plates"):
        forge.main()
    assert (out / "prompt.txt").read_text() == "good"
    assert [p.name for p in tmp_path.iterdir()] == ["S010"]  # no staging left behind


@pytest.mark.parametrize("style", ["space", "equals"])
def test_move_scene_argument_both_ways(tmp_path, monkeypatch, style):
    scene, out = tmp_path / "mi escena.blend", tmp_path / "sal ida.blend"
    scene.write_text("x")
    seen = {}

    def fake(cmd, **kw):
        seen["cmd"] = cmd
        out.write_text("new")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    given = ["--scene", str(scene)] if style == "space" else [f"--scene={scene}"]
    monkeypatch.setattr(
        sys, "argv", ["move.py", *given, "--move", "dolly_in", "--out", str(out), "--amount=-0.1"]
    )
    monkeypatch.setattr(move.subprocess, "run", fake)
    import blenderbin

    monkeypatch.setattr(blenderbin, "require", lambda: "blender")
    move.launch()
    assert seen["cmd"][2] == str(scene) and not any("--scene" in c for c in seen["cmd"])
    inner = move.parser().parse_args(seen["cmd"][seen["cmd"].index("--") + 1 :])
    assert inner.out == str(out) and inner.amount == -0.1


# ---------------------------------------------------------------- environment


def test_missing_denoiser_is_a_blocker_for_cycles_only(monkeypatch):
    fail = "BCF_DENOISE fail Error: Failed to denoise, built without OpenImageDenoise"
    assert doctor.denoise_state("BCF_DENOISE ok")[0]
    ok, why = doctor.denoise_state(fail)
    assert not ok and "--engine eevee" in why and "--denoise off" in why
    assert not doctor.denoise_state("BCF_DENOISE ok\nWARN built without OpenImageDenoise")[0]
    assert not doctor.denoise_state("")[0]
    import blenderbin

    monkeypatch.setattr(blenderbin, "find", lambda: "blender")
    monkeypatch.setattr(doctor, "run", lambda *a, **k: (0, fail))
    assert doctor.check_denoise("cycles")[0] == "BLOCKER"
    assert doctor.check_denoise("eevee")[0] == "WARN"
    with pytest.raises(SystemExit, match="denoise off"):
        monkeypatch.setattr(doctor, "ffmpeg_missing", lambda *_: [])
        forge.preflight("cycles", "on")
    forge.preflight("eevee", "on")
    forge.preflight("cycles", "off")


def test_ffmpeg_features_are_looked_up():
    names = {"encoders": {"libx264"}, "filters": set()}
    assert doctor.ffmpeg_missing(["h264"], names.get) == []
    assert doctor.ffmpeg_missing(["master", "exr"], names.get) == [
        "encoder prores_ks",
        "filter tonemap",
        "filter zscale",
    ]
    for kind in ("master", "h264", "webm"):  # the table matches what is really asked of ffmpeg
        cmd = encode_delivery.build_cmd("f", "o", 24, None, kind)
        assert doctor.FFMPEG_NEEDS[kind][0][1] == cmd[cmd.index("-c:v") + 1]


# ---------------------------------------------------------------- camera projection


def test_known_point_projects_to_its_pixel():
    # camera at (0, -4, 1) looking down +Y: camera X = world X, camera Y = world Z
    c2w = [[1, 0, 0, 0], [0, 0, -1, -4], [0, 1, 0, 1], [0, 0, 0, 1]]
    w2c = guide.w2c_opencv(c2w)
    for w, h in ((1920, 1080), (1080, 1920)):
        k = guide.intrinsics(50, 36, 24, "AUTO", w, h)
        assert guide.project(w2c, k, (0, 0, 1))[:2] == pytest.approx((w / 2, h / 2))
        f = 50 / 36 * max(w, h)
        x, y, depth = guide.project(w2c, k, (0.2, 0, 1.3))
        assert (x, y, depth) == pytest.approx((w / 2 + f * 0.05, h / 2 - f * 0.075, 4))
        assert guide.project(w2c, k, (0, -5, 1)) is None  # behind the camera


def test_track_point_flags_crop():
    c2w = [[1, 0, 0, 0], [0, 0, -1, -4], [0, 1, 0, 1], [0, 0, 0, 1]]
    w2c, k = guide.w2c_opencv(c2w), guide.intrinsics(50, 36, 24, "AUTO", 1920, 1080)
    cube = [(x, y, z) for x in (-0.2, 0.2) for y in (-0.2, 0.2) for z in (0.8, 1.2)]
    p = guide.track_point(w2c, k, cube, 1920, 1080, 7)
    assert p["frame"] == 7 and p["x"] == 0.5 and p["inside"] and not p["cropped"]
    side = guide.track_point(w2c, k, [(x + 1.4, y, z) for x, y, z in cube], 1920, 1080, 0)
    assert side["cropped"] and side["inside"]


def test_guide_check_reads_masks():
    w, h = 160, 90
    point = {"x": 0.5, "y": 0.5, "w": 0.25, "h": 0.4, "inside": True, "cropped": False}

    def mask(x0, x1):
        return bytes(
            255 if x0 <= x < x1 and 27 <= y < 63 else 0 for y in range(h) for x in range(w)
        )

    assert guide_check.check_mask(mask(60, 100), w, h, point, 0) == []
    assert any("centre" in e for e in guide_check.check_mask(mask(80, 120), w, h, point, 0))
    assert any("cut by the frame" in e for e in guide_check.check_mask(mask(0, 40), w, h, point, 0))
    assert guide_check.check_mask(mask(0, 40), w, h, point | {"cropped": True}, 0) == []
    assert any("missing" in e for e in guide_check.check_mask(bytes(w * h), w, h, point, 0))
    assert any(
        "black or white" in e
        for e in guide_check.check_mask(bytes([128]) * (w * h), w, h, point, 0)
    )
    assert guide_check.check_depth(bytes([255]) * 4, bytes([255]) * 4, 0)
    assert guide_check.check_depth(bytes([120]) * 4, bytes([255]) * 4, 0) == []


# ---------------------------------------------------------------- manifest


def test_manifest_rejects_bad_content(tmp_path):
    good = demo_compare.plan()
    assert manifest.check(good) == []
    good["files"] = [{"path": "../secret", "sha256": "x"}]
    assert any("relative path" in e for e in manifest.check(good))
    good["files"] = [{"path": "C:/x", "sha256": "x"}]
    assert manifest.check(good)
    bad = demo_compare.plan()
    bad["approved"]["cuts"] = [200]
    bad["timing"]["frame_count"] = True
    assert len(manifest.check(bad)) >= 1
    assert manifest.check({"schema": "other"}) and manifest.check([])


def test_old_pack_says_what_it_cannot_give(tmp_path):
    fill(
        tmp_path / "p",
        {"still.json": json.dumps({"shot": "S", "resolution": [64, 36], "move": None})},
    )
    data = manifest.read(str(tmp_path / "p"))
    assert data["legacy"] and any("framing" in c for c in data["cannot_provide"])
    assert data["timing"]["frame_count"] is None
    still = {
        "shot": "S",
        "resolution": [64, 36],
        "move": {"frames": [1, 48], "fps": 24.0, "move": "orbit"},
    }
    fill(tmp_path / "p", {"still.json": json.dumps(still)})
    assert manifest.read(str(tmp_path / "p"))["timing"]["interval"] == [0, 48]


def test_verify_finds_changed_files(tmp_path):
    fill(tmp_path, {"a.txt": "1"})
    data = {"files": manifest.fingerprint(str(tmp_path))}
    assert manifest.verify(str(tmp_path), data) == []
    fill(tmp_path, {"a.txt": "2"})
    assert manifest.verify(str(tmp_path), data) == ["a.txt: changed since the manifest was written"]


def test_sequence_moves_tracks_and_cuts(tmp_path):
    for sid in ("S010", "S020"):
        d = demo_compare.plan()
        d["shot_id"], d["approved"]["cuts"], d["references"] = sid, [], []
        d["timing"] |= {"frame_count": 48, "interval": [0, 48]}
        d["approved"]["framing"]["track"] = d["approved"]["framing"]["track"][:2]
        (tmp_path / sid).mkdir()
        manifest.write_json(str(tmp_path / sid / manifest.NAME), d)
    seq = manifest.sequence(str(tmp_path), ["S010", "S020"])
    assert manifest.check(seq) == [] and seq["approved"]["cuts"] == [48]
    assert [p["frame"] for p in seq["approved"]["framing"]["track"]] == [0, 1, 48, 49]


# ---------------------------------------------------------------- comparison


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")
    out = tmp_path_factory.mktemp("demo")
    p = subprocess.run(
        [sys.executable, str(SCRIPTS / "demo_compare.py"), "--out", str(out)], capture_output=True, text=True,
        encoding="utf-8",
    )  # fmt: skip
    assert p.returncode == 0, p.stdout + p.stderr
    return out


def report(folder):
    rep = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    return rep, {c["id"]: c for c in rep["checks"]}


def test_acceptance_three_videos(demo):
    rep, c = report(demo / "1_coincide")
    assert rep["overall"] == "pass" and abs(c["cut_1"]["observed"] - 48) <= 1
    rep, c = report(demo / "2_desviado")
    assert rep["overall"] == "deviates" and abs(c["cut_1"]["observed"] - 56) <= 1
    got = [r for r in c["framing"]["samples"] if "observed" in r]
    assert len(got) >= 8 and all(abs(r["dx_pct_width"] - 10) <= 2 for r in got)
    assert not any(48 <= r["frame"] < 56 for r in got)  # frames of the late cut are not compared
    rep, c = report(demo / "3_oculto")
    assert c["framing"]["status"] == "indeterminate" and c["cut_1"]["status"] == "pass"
    assert c["framing"]["observed"] is None and rep["overall"] == "indeterminate"
    for case in ("1_coincide", "2_desviado", "3_oculto"):
        assert (demo / case / "comparison.png").stat().st_size > 1000
        assert "Límites" in (demo / case / "report.html").read_text(encoding="utf-8")


def test_command_line_contract(demo, tmp_path):
    codes = {"1_coincide": 0, "2_desviado": 3, "3_oculto": 4}
    for case, code in codes.items():
        cmd = [sys.executable, str(SCRIPTS / "compare.py"), "--plan", str(demo / "shot.json")]
        cmd += ["--video", str(demo / f"{case}.mp4"), "--approved", str(demo / "aprobado.mp4")]
        cmd += ["--out", str(tmp_path / case)]
        assert subprocess.run(cmd, capture_output=True).returncode == code
        rep, c = report(tmp_path / case)
        assert rep["schema"] == "bcf.report/1" and len(rep["video"]["sha256"]) == 64
        for check in rep["checks"]:
            assert {"expected", "observed", "unit", "tolerance", "frames", "status"} <= set(check)


def test_manual_marks(demo, tmp_path):
    marks = tmp_path / "m.json"
    marks.write_text(json.dumps({"points": [
        {"frame": 12, "x": 0.4375, "y": 0.5}, {"frame": 60, "visible": False}]}))  # fmt: skip
    rep = compare.run(
        str(demo / "shot.json"), str(demo / "2_desviado.mp4"), str(tmp_path / "r"), None, str(marks)
    )
    rows = {r["frame"]: r for r in rep["checks"][-1]["samples"]}
    assert rows[12]["how"] == "marca manual" and rows[12]["dx_pct_width"] == pytest.approx(
        10, abs=0.5
    )
    assert rows[60]["reason"] == "marcado a mano como no visible"
    # without an approved video, one mark followed through the shot is enough for that shot
    marks.write_text(json.dumps({"points": [{"frame": 0, "x": 0.40, "y": 0.5, "track": True}]}))
    rep = compare.run(
        str(demo / "shot.json"),
        str(demo / "2_desviado.mp4"),
        str(tmp_path / "r2"),
        None,
        str(marks),
    )
    rows = [r for r in rep["checks"][-1]["samples"] if r["frame"] < 48]
    assert all(abs(r["dx_pct_width"] - 10) <= 2 for r in rows)
    for bad in (
        {"points": [{"frame": 999, "x": 0, "y": 0}]},
        {"points": [{"frame": 1, "x": True, "y": 0}]},
        {},
    ):
        marks.write_text(json.dumps(bad))
        with pytest.raises(SystemExit, match="annotations"):
            compare.run(
                str(demo / "shot.json"),
                str(demo / "2_desviado.mp4"),
                str(tmp_path / "r3"),
                None,
                str(marks),
            )


def test_other_rate_and_shape(demo, tmp_path):
    fast, tall = tmp_path / "fast.mp4", tmp_path / "tall.mp4"
    src = ["ffmpeg", "-v", "error", "-i", str(demo / "1_coincide.mp4")]
    subprocess.run([*src, "-vf", "fps=30", str(fast)], check=True)
    subprocess.run([*src, "-vf", "crop=200:360", str(tall)], check=True)
    rep = compare.run(
        str(demo / "shot.json"), str(fast), str(tmp_path / "a"), str(demo / "aprobado.mp4")
    )
    c = {x["id"]: x for x in rep["checks"]}
    assert c["fps"]["status"] == "deviates" and abs(c["cut_1"]["observed"] - 48) <= 1
    rep = compare.run(
        str(demo / "shot.json"), str(tall), str(tmp_path / "b"), str(demo / "aprobado.mp4")
    )
    c = {x["id"]: x for x in rep["checks"]}
    assert c["aspect"]["status"] == "deviates" and c["framing"]["status"] == "indeterminate"


def test_dissolve_and_flash_are_not_clean_cuts():
    def flat(v):
        return bytes([v]) * 600

    fade = [flat(min(200, 20 + 9 * i)) for i in range(30)]
    assert compare.find_cuts(fade) == []
    flash = [flat(40)] * 10 + [flat(240)] + [flat(40)] * 10
    assert compare.find_cuts(flash) == []
    assert compare.find_cuts([flat(40)] * 10 + [flat(200)] * 10) == [10]
    checks, pairs = compare.check_cuts(demo_compare.plan(), [], 24)
    assert checks[0]["status"] == "indeterminate" and pairs == {}
    checks, _ = compare.check_cuts(demo_compare.plan(), [48, 70], 24)
    assert checks[0]["status"] == "pass" and checks[1]["status"] == "deviates"


def test_flat_or_repeated_subject_is_indeterminate():
    w, h = 64, 36
    flat = bytes([90]) * (w * h)
    assert compare.search(flat, (0.5, 0.5), (0.3, 0.4), flat, w, h)[0] is None
    tiles = bytes((x // 4 * 37 + y // 4 * 11) % 3 * 100 for y in range(h) for x in range(w))
    hit, why = compare.search(tiles, (0.5, 0.5), (0.25, 0.4), tiles, w, h)
    assert hit is None and "igual de parecidos" in why


def test_bad_video_inputs(demo, tmp_path):
    for bad in ("https://example.com/a.mp4", str(tmp_path / "no.mp4"), str(demo / "shot.json")):
        with pytest.raises(SystemExit):
            compare.run(str(demo / "shot.json"), bad, str(tmp_path / "x"))


# ---------------------------------------------------------------- assets


class FakeOpener:
    def __init__(self, body):
        self.body = body

    def open(self, req, timeout):
        assert timeout and req.get_header("Authorization") is None
        return io.BytesIO(self.body)


def test_asset_download_is_verified(tmp_path):
    body, url = b"hdr", "https://dl.polyhaven.org/a.hdr"
    dest = tmp_path / "a.hdr"
    good = hashlib.md5(body).hexdigest()
    fetch_asset.download(url, str(dest), "polyhaven", good, 3, FakeOpener(body))
    dest.write_bytes(b"valid")
    for md5, size in (("0" * 32, 3), (good, 99)):
        with pytest.raises(SystemExit):
            fetch_asset.download(url, str(dest), "polyhaven", md5, size, FakeOpener(body))
    assert dest.read_bytes() == b"valid" and not (tmp_path / "a.hdr.part").exists()
    for bad in (
        "http://dl.polyhaven.org/a",
        "https://dl.polyhaven.org.evil.com/a",
        "file:///etc/passwd",
    ):
        with pytest.raises(SystemExit, match="not an official"):
            fetch_asset.download(bad, str(dest), "polyhaven", opener=FakeOpener(body))


# ---------------------------------------------------------------- A/B

TRIALS = ROOT / "examples/ab/trials.test.csv"


def test_ab_report_numbers():
    rows = ab.load(str(TRIALS))
    assert ab.fairness(rows) == []
    res = ab.summarise(rows, 0.5)
    assert res["native"]["attempts"] == 4 and res["native"]["failed_attempts"] == 1
    assert res["native"]["cost_per_approved_usd"] == pytest.approx(4 + 22 * 0.5)
    assert res["forge"]["approval_rate"] == 0.5
    none = [r | {"approved": "no"} for r in rows]
    zero = ab.summarise(none)["forge"]
    assert zero["zero_approvals"] and zero["cost_per_approved_usd"] is None
    other = [r | ({"model": "x"} if r["arm"] == "forge" else {}) for r in rows]
    assert any("model differs" in e for e in ab.fairness(other))


def test_ab_camera_and_deformation_are_counted_apart(tmp_path):
    rows = ab.load(str(TRIALS))
    assert {r["camera"] for r in rows} == {""}  # older files without the columns still load
    text = TRIALS.read_text().splitlines()
    scored = [text[0] + ",camera,deformation"]
    for line in text[1:]:
        failed = ",failed," in line
        scored.append(line + (",," if failed else ",pass,blocking"))
    path = tmp_path / "scored.csv"
    path.write_text("\n".join(scored) + "\n")
    res = ab.summarise(ab.load(str(path)))
    assert res["forge"]["camera"]["pass"] == 2 and res["forge"]["deformation"]["blocking"] == 2
    assert res["native"]["camera"][""] == 1  # the failed attempt has no clip to score
    assert res["native"]["approved_shots"] == 1  # approval is untouched by the new columns
    bad = path.read_text().replace(",pass,blocking", ",good,blocking", 1)
    path.write_text(bad)
    with pytest.raises(SystemExit, match="camera 'good'"):
        ab.load(str(path))
    failed = "\n".join(scored).replace(
        ",failed,,1.00,0,1,,test,,", ",failed,,1.00,0,1,,test,pass,", 1
    )
    path.write_text(failed + "\n")
    with pytest.raises(SystemExit, match="no clip to score"):
        ab.load(str(path))


def test_ab_blind_circuit(tmp_path):
    rows = ab.load(str(TRIALS))
    for r in rows:
        if r["status"] == "ok":
            clip = tmp_path / f"{r['brief']}_{r['arm']}_{r['attempt']}.mp4"
            clip.write_bytes(os.urandom(8))
            r["clip"] = str(clip)
            r["approved"] = ""
    out, key = tmp_path / "blind", tmp_path / "key.csv"
    with pytest.raises(SystemExit, match="outside"):
        ab.blind(rows, str(out), str(out / "key.csv"), 1)
    ab.blind(rows, str(out), str(key), 1)
    seen = " ".join(p.name for p in out.iterdir()) + (out / "scores.csv").read_text()
    assert "native" not in seen and "forge" not in seen
    with pytest.raises(SystemExit, match="not scored"):
        ab.apply_scores(rows, str(out / "scores.csv"), str(key))
    with open(key, newline="") as f:
        names = [r["file"] for r in csv.DictReader(f)]
    with open(out / "scores.csv", "w", newline="") as f:
        csv.writer(f).writerows(
            [("file", "brief", "approved", "reason"), *((n, "", "yes", "") for n in names)]
        )
    done = ab.apply_scores(rows, str(out / "scores.csv"), str(key))
    assert [r["approved"] for r in done if r["status"] == "failed"] == ["no"]
    assert ab.summarise(done)["forge"]["approved_shots"] == 2


def test_lock_threads_do_not_matter_across_folders(tmp_path):
    errs = []

    def use(name):
        try:
            with workdir.lock(str(tmp_path / name)):
                pass
        except SystemExit as e:
            errs.append(e)

    ts = [threading.Thread(target=use, args=(f"S{i}",)) for i in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert errs == []
