"""v1.5: baked moves, guide-clip camera math, multi-model packs, forge routing. Pure Python."""

import importlib.util
import math
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".claude/skills/blender-cinema/scripts"
sys.path.insert(0, str(SCRIPTS))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


move = _load("move")
guide = _load("guide")
pack = _load("pack_shot")
forge = _load("forge")
build = _load("build_scene")

CAM, TARGET = (0.0, -4.0, 1.0), (0.0, 0.0, 1.0)  # looking down +Y at 4 m


# ---------------------------------------------------------------- move


def test_ease_endpoints_and_peak():
    assert move.ease(0) == 0 and move.ease(1) == 1 and move.ease(0.5) == 0.5
    h = 1e-5
    peak = max((move.ease(t + h) - move.ease(t)) / h for t in [i / 1000 for i in range(1000)])
    assert peak == pytest.approx(move.EASE_PEAK, abs=1e-3)  # smoothstep peaks at 1.5x the average
    assert move.ease(0.3, "linear") == 0.3


def test_dolly_and_crane():
    loc, aim, _ = move.pose("dolly_in", 1, CAM, TARGET, 50)
    assert math.dist(loc, TARGET) == pytest.approx(3.0) and aim is None  # 25% of 4 m
    loc, _, _ = move.pose("dolly_out", 1, CAM, TARGET, 50)
    assert math.dist(loc, TARGET) == pytest.approx(5.0)
    loc, aim, _ = move.pose("crane_up", 1, CAM, TARGET, 50)
    assert loc[:2] == CAM[:2] and loc[2] == pytest.approx(1 + 1.2) and aim == TARGET


def test_truck_goes_to_camera_right():
    loc, aim, _ = move.pose("truck_right", 1, CAM, TARGET, 50)
    assert loc[0] == pytest.approx(0.8) and aim is None  # +X is right when looking down +Y
    loc, _, _ = move.pose("truck_left", 1, CAM, TARGET, 50)
    assert loc[0] == pytest.approx(-0.8)


def test_orbit_keeps_distance_and_arc():
    loc, aim, _ = move.pose("orbit", 1, CAM, TARGET, 50, arc=30)
    assert math.dist(loc, TARGET) == pytest.approx(4.0) and aim == TARGET
    v0, v1 = (0, -4), (loc[0] - TARGET[0], loc[1] - TARGET[1])
    ang = math.degrees(math.atan2(v0[0] * v1[1] - v0[1] * v1[0], v0[0] * v1[0] + v0[1] * v1[1]))
    assert ang == pytest.approx(30)
    half, _, _ = move.pose("turntable", 0.5, CAM, TARGET, 50)
    assert half[1] == pytest.approx(4.0)  # linear: half way round at t = 0.5


def test_pan_left_turns_view_left():
    loc, aim, _ = move.pose("pan_left", 1, CAM, TARGET, 50, arc=10)
    assert loc == CAM and aim[0] < 0  # looking down +Y, left is -X


def test_static_and_zoom():
    assert move.pose("static", 0.7, CAM, TARGET, 50) == (CAM, None, 50)
    assert move.pose("crash_zoom_in", 1, CAM, TARGET, 50)[2] == pytest.approx(80)


def test_plan_judder_limit():
    frames, arc, notes = move.plan("orbit", 5, 24, 36, 50)
    limit = move.max_arc(5, 36, 50)
    assert frames == 120 and arc == pytest.approx(0.9 * limit, abs=0.01) and notes
    assert limit == pytest.approx(5.66 * 5 / 1.5, abs=0.05)
    with pytest.raises(SystemExit, match="HFOV/7"):
        move.plan("orbit", 5, 24, 36, 50, arc=40)
    assert move.plan("orbit", 5, 24, 36, 50, arc=40, allow_fast=True)[1] == 40
    with pytest.raises(SystemExit, match="cannot be baked"):
        move.plan("fpv", 5, 24, 36, 50)


# ---------------------------------------------------------------- guide camera math

IDENT = [[1.0, 0, 0, 0], [0, 1.0, 0, 0], [0, 0, 1.0, 0], [0, 0, 0, 1.0]]


def _apply(m, p):
    return [sum(m[i][k] * (list(p) + [1])[k] for k in range(4)) for i in range(3)]


def test_opencv_convention():
    w2c = guide.w2c_opencv(IDENT)
    x, y, z = _apply(w2c, (0.5, 0.2, -5))  # 5 m in front of a Blender camera, up and right
    assert z == pytest.approx(5) and x == pytest.approx(0.5) and y == pytest.approx(-0.2)


def test_rigid_inverse_roundtrip():
    c = math.cos(0.3)
    s = math.sin(0.3)
    m = [[c, -s, 0, 1.0], [s, c, 0, 2.0], [0, 0, 1, 3.0], [0, 0, 0, 1]]
    back = guide.matmul(m, guide.rigid_inverse(m))
    for i in range(4):
        for j in range(4):
            assert back[i][j] == pytest.approx(IDENT[i][j], abs=1e-12)


def test_intrinsics_sensor_fit():
    k = guide.intrinsics(50, 36, 24, "AUTO", 1920, 1080)
    assert k["fx"] == pytest.approx(50 / 36 * 1920) and (k["cx"], k["cy"]) == (960, 540)
    assert guide.intrinsics(50, 36, 24, "AUTO", 1080, 1920)["fx"] == pytest.approx(50 / 36 * 1920)
    assert guide.intrinsics(50, 36, 24, "VERTICAL", 1920, 1080)["fy"] == pytest.approx(
        50 / 24 * 1080
    )
    assert guide.intrinsics(50, 36, 24, "HORIZONTAL", 1080, 1920)["fx"] == pytest.approx(
        50 / 36 * 1080
    )


def test_duration_notes():
    assert guide.duration_notes(24, 24) and guide.duration_notes(24 * 20, 24)
    assert guide.duration_notes(120, 24) == []
    assert guide.resolution("9:16", 1280) == (720, 1280)


# ---------------------------------------------------------------- packs and routing


def test_kling_request_only_documented_axes():
    req, describe = pack.kling_request("truck_left", has_end=False)
    cfg = req["camera_control"]["config"]
    assert cfg["horizontal"] == -5 and sum(1 for v in cfg.values() if v) == 1 and not describe
    req, describe = pack.kling_request("dolly_in", has_end=False)
    assert "camera_control" not in req and describe  # undocumented axis: the prompt carries it
    req, describe = pack.kling_request("crane_up", has_end=True)
    assert "image_tail" in req and "camera_control" not in req and not describe  # never two moves


def test_forge_carry():
    assert forge.resolve_carry("higgsfield", None, "orbit") == "preset"
    assert forge.resolve_carry("kling", None, "orbit") == "pair"
    assert forge.resolve_carry("kling", None, "fpv") == "preset"
    assert forge.resolve_carry("generic", None, "static") == "preset"
    assert forge.resolve_carry("reference", None, "static") == "guide"
    with pytest.raises(SystemExit):
        forge.resolve_carry("reference", None, "fpv")
    with pytest.raises(SystemExit):
        forge.resolve_carry("reference", "pair", "orbit")


def test_bakeable_moves_exist_in_map():
    import json

    mapping = json.load(open(pack.MAP, encoding="utf-8"))
    assert move.BAKEABLE <= set(mapping["moves"])
    assert (
        set(json.load(open(pack.MODELS_JSON, encoding="utf-8"))["kling"]["camera_control"]["moves"])
        <= move.BAKEABLE
    )


def test_importers_cover_common_formats():
    assert {".glb", ".gltf", ".obj", ".fbx", ".stl", ".ply", ".usdz"} <= set(build.IMPORTERS)


# ---------------------------------------------------------------- v1.6


def test_rack_focus_pulls_to_subject():
    assert "rack_focus" in move.BAKEABLE
    assert move.pose("rack_focus", 0.5, CAM, TARGET, 50) == (CAM, None, 50)  # camera holds
    assert move.focus(0, 4.0) == pytest.approx(12.0) and move.focus(1, 4.0) == pytest.approx(4.0)
    assert move.plan("rack_focus", 3, 24, 36, 50)[0] == 72


def test_shot_args_from_shotlist():
    project = {"fps": 24, "aspect": "9:16", "_path": "/proj/shots.json"}
    base = {"subject": None, "model": "kling", "purpose": "hero", "quality": "draft"}
    shot = {"id": "S020", "duration_frames": 120, "camera_move": "dolly_in",
            "description": "a red car at night", "subject_file": "car.glb"}  # fmt: skip
    args = forge.shot_args(shot, project, base, "/out")
    kv = dict(zip(args[::2], args[1::2], strict=True))
    assert kv["--subject"] == "a red car at night" and kv["--seconds"] == "5"
    assert kv["--aspect"] == "9:16" and kv["--model"] == "kling" and kv["--move"] == "dolly_in"
    assert kv["--out"].endswith("S020") and kv["--subject-file"].replace("\\", "/").endswith(
        "proj/car.glb"
    )


def test_shot_args_live_scene():
    project = {"fps": 24, "_path": "/proj/shots.json"}
    base = {"subject": "a vase", "model": "higgsfield", "purpose": "packshot",
            "quality": "draft", "scene": "live.blend", "subject_prefix": "Vase"}  # fmt: skip
    args = forge.shot_args({"id": "S010", "duration_frames": 48}, project, base, "o")
    kv = dict(zip(args[::2], args[1::2], strict=True))
    assert kv["--scene"].endswith("live.blend") and kv["--subject-prefix"] == "Vase"
    base["subject_prefix"] = "SUBJECT"  # the default is not passed
    assert "--subject-prefix" not in forge.shot_args(
        {"id": "S010", "duration_frames": 48}, project, base, "o"
    )


def test_blender_candidates_newest_first(tmp_path):
    import blenderbin

    for v in ("4.2", "5.2", "4.5"):
        d = tmp_path / "Blender Foundation" / f"Blender {v}"
        d.mkdir(parents=True)
        (d / "blender.exe").write_text("")
    found = blenderbin.candidates("win32", {"ProgramFiles": str(tmp_path)})
    assert [pathlib.Path(p).parent.name for p in found] == [
        "Blender 5.2",
        "Blender 4.5",
        "Blender 4.2",
    ]


def test_doctor_install_commands_official_only():
    doctor = _load("doctor")
    for tool in ("blender", "ffmpeg", "uv", "python"):
        for plat in ("win32", "darwin", "linux"):
            cmd = doctor.install_cmd(tool, plat)
            assert cmd and any(
                k in cmd for k in ("winget", "brew", "apt-get", "snap", "astral.sh")
            ), (tool, plat, cmd)
    assert doctor.install_cmd("gpu", "win32") is None  # hardware: nothing to install
    assert doctor.os_key("win32") == "win" and doctor.os_key("linux") == "linux"


def test_seedance_request_limits():
    import pack_shot

    r = pack_shot.seedance_request(2.0, "9:16")
    assert r["duration"] == 4 and r["aspect_ratio"] == "9:16" and r["generate_audio"] is False
    assert pack_shot.seedance_request(41.5, "2.39:1")["duration"] == 30
    assert (
        pack_shot.seedance_request(5.2, "2.39:1")["aspect_ratio"] == "16:9"
    )  # not in the API list
