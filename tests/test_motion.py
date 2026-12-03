"""v1.8 physical motion and sound: trajectories, attitude, camera, Doppler, the animate stage
and baked packs. No Blender."""

import importlib.util
import json
import math
import pathlib
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILL = ROOT / ".claude/skills/blender-cinema"
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


motion = _load("motion")
sound = _load("sound")
project = _load("project")
forge = _load("forge")
pack = _load("pack_shot")

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")

STRAIGHT = [(0.0, -60.0, 0.0), (0.0, 0.0, 0.0), (0.0, 60.0, 0.0)]


def angle(q1, q2):
    d = abs(sum(a * b for a, b in zip(q1, q2, strict=True)))
    return 2 * math.degrees(math.acos(min(1.0, d)))


# ---------------------------------------------------------------- trajectory


def test_speed_stays_within_the_rig_limits():
    tr = motion.trajectory(STRAIGHT, "vehicle", fps=24)
    lim = tr["limits"]
    assert max(tr["speed"]) <= lim["vmax"] * 1.05
    # it accelerates from rest no harder than the rig can
    dv = [(b - a) * 24 for a, b in zip(tr["speed"], tr["speed"][1:], strict=False)]
    assert max(dv) <= lim["a_acc"] * 1.3


def test_lateral_acceleration_limits_speed_in_a_curve():
    # a tight hairpin: the speed at the apex is bounded by sqrt(a_lat / curvature)
    hairpin = [
        (-20.0, -40.0, 0.0),
        (-10.0, 0.0, 0.0),
        (0.0, 6.0, 0.0),
        (10.0, 0.0, 0.0),
        (20.0, -40.0, 0.0),
    ]
    curve = motion.trajectory(hairpin, "vehicle", fps=24)
    straight = motion.trajectory(STRAIGHT, "vehicle", fps=24)
    apex = min(range(len(curve["pos"])), key=lambda i: -curve["pos"][i][1])
    assert curve["speed"][apex] < 0.7 * max(straight["speed"])


def test_variants_order_the_pace():
    tops = [
        max(motion.trajectory(STRAIGHT, "vehicle", variant=v)["speed"])
        for v in ("calm", "normal", "aggressive")
    ]
    assert tops[0] < tops[1] < tops[2]


def test_motion_is_scale_invariant_in_body_lengths():
    big = motion.trajectory([motion.mul(p, 4) for p in STRAIGHT], "vehicle", size=18.0)
    small = motion.trajectory(STRAIGHT, "vehicle", size=4.5)
    assert len(big["pos"]) == pytest.approx(len(small["pos"]), abs=2)
    assert max(big["speed"]) == pytest.approx(4 * max(small["speed"]), rel=0.02)


def test_vehicle_stays_on_the_ground():
    wps = [(0.0, 0.0, 0.0), (5.0, 20.0, 3.0), (0.0, 40.0, -2.0)]
    tr = motion.trajectory(wps, "vehicle")
    assert {round(p[2], 6) for p in tr["pos"]} == {0.0}


def test_approach_ends_on_the_mark_and_stops():
    cam, mark = (0.0, -20.0, 1.5), (0.0, 0.0, 0.0)
    wps, v0, v1 = motion.preset_path("approach", cam, mark, 4.5)
    assert v1 == 0.0
    tr = motion.trajectory(wps, "vehicle", size=4.5, v_end=v1)
    assert motion.norm(motion.sub(tr["pos"][-1], mark)) < 0.05
    assert tr["speed"][-1] < 0.5


@pytest.mark.parametrize("name", motion.PATHS)
def test_every_preset_path_goes_through_the_mark(name):
    cam, mark = (-12.0, -6.0, 1.6), (0.0, 0.0, 0.0)
    wps, _, _ = motion.preset_path(
        name, cam, mark, 4.5, "drone" if name == "flyover" else "vehicle"
    )
    assert min(motion.norm(motion.sub(p, mark)) for p in wps) < 4.5


def test_waypoints_parse_and_reject_garbage():
    assert motion.parse_waypoints("0,0,0; 1,2,3") == [(0.0, 0.0, 0.0), (1.0, 2.0, 3.0)]
    with pytest.raises((ValueError, SystemExit)):
        motion.parse_waypoints("0,0;1,2,3")


# ---------------------------------------------------------------- attitude and camera


def test_vehicle_heading_follows_the_path_and_quats_are_continuous():
    tr = motion.trajectory([(0.0, 0.0, 0.0), (20.0, 20.0, 0.0), (40.0, 20.0, 0.0)], "vehicle")
    quats, extra = motion.attitude(tr, "vehicle", "-y")
    assert all(
        sum(a * b for a, b in zip(q1, q2, strict=True)) > 0
        for q1, q2 in zip(quats, quats[1:], strict=False)
    )
    assert max(angle(q1, q2) for q1, q2 in zip(quats, quats[1:], strict=False)) < 15
    assert {"steer", "wheel_spin"} <= set(extra)


def test_drone_tilts_into_its_acceleration():
    tr = motion.trajectory(STRAIGHT, "drone", size=0.35, v_start=0.0, v_end=0.0)  # take off, stop
    quats, extra = motion.attitude(tr, "drone", "+y")
    level = (1.0, 0.0, 0.0, 0.0)
    i = max(range(len(tr["acc"])), key=lambda k: motion.norm(tr["acc"][k]))
    assert angle(quats[i], level) > 5  # leaning while it speeds up or brakes
    assert all(0.0 <= t <= 1.0 for t in extra["throttle"])


def test_chase_camera_follows_and_keep_camera_stays():
    tr = motion.trajectory(STRAIGHT, "vehicle")
    cam, aim = (10.0, -60.0, 1.5), (0.0, -60.0, 0.5)
    pos, _ = motion.camera_path(tr, "keep", cam, aim, 4.5)
    assert {tuple(p) for p in pos} == {cam}
    pos, aims = motion.camera_path(tr, "chase", cam, aim, 4.5)
    gaps = [motion.norm(motion.sub(p, s)) for p, s in zip(pos, tr["pos"], strict=True)]
    assert max(gaps[len(gaps) // 2 :]) < 6 * 4.5  # it keeps up


def test_shake_is_deterministic_and_none_is_still():
    a = motion.shake(48, 24, "handheld", 1.0, seed=3)
    assert a == motion.shake(48, 24, "handheld", 1.0, seed=3)
    assert a != motion.shake(48, 24, "handheld", 1.0, seed=4)
    assert motion.shake(48, 24, "none") == [(0.0, 0.0, 0.0)] * 48
    assert max(abs(x) for f in motion.shake(48, 24, "tripod") for x in f) < max(
        abs(x) for f in a for x in f
    )


# ---------------------------------------------------------------- sound


def _pass_motion():
    tr = motion.trajectory(
        [(-60.0, 8.0, 0.0), (0.0, 8.0, 0.0), (60.0, 8.0, 0.0)], "vehicle", size=4.5
    )
    n = len(tr["pos"])
    cam = [(0.0, 0.0, 1.5)] * n
    aim = [(0.0, 10.0, 1.0)] * n
    _, extra = motion.attitude(tr, "vehicle")
    return tr, motion.motion_data(tr, cam, aim, extra)


def test_doppler_drops_the_pitch_as_it_passes():
    assert sound.doppler(-20.0) > 1.0 > sound.doppler(20.0)
    v = 30.0  # constant speed: approaching vs receding ratio is (c + v) / (c - v)
    assert sound.doppler(-v) / sound.doppler(v) == pytest.approx((343 + v) / (343 - v), rel=1e-6)


def test_pass_by_pans_left_to_right_and_is_closest_in_the_middle():
    tr, data = _pass_motion()
    f = data["frames"]
    assert f[0]["pan"] < -0.3 and f[-1]["pan"] > 0.3
    assert f[0]["radial"] < 0 < f[-1]["radial"]  # approaching, then receding
    assert 0.3 < data["closest_frame"] / len(f) < 0.7


def test_gain_pan_and_air_are_sane():
    assert sound.gain(1.0, 3.0) == 1.0 and sound.gain(30.0, 3.0) == pytest.approx(0.1)
    left, right = sound.pan_gains(0.0)
    assert left == pytest.approx(right) and left**2 + right**2 == pytest.approx(1.0)
    assert sound.pan_gains(-1.0)[1] == pytest.approx(0.0, abs=1e-9)
    assert sound.air_alpha(100.0) < sound.air_alpha(1.0)


def test_sound_hears_a_model_car_at_real_scale():
    assert sound.real_scale("vehicle", 1.0) == pytest.approx(4.5)
    assert sound.real_scale("vehicle", None) == 1.0
    assert sound.RIG_SIZE == {k: v["size"] for k, v in motion.RIGS.items()}


def test_render_is_louder_when_close():
    tr, data = _pass_motion()
    data["summary"] = {"rig": "vehicle", "size": 4.5}
    left, right = sound.render(data, seconds=len(data["frames"]) / 24)
    n = len(left)
    k = int(data["closest_frame"] / 24 * sound.RATE)
    w = sound.RATE // 10

    def rms(a, i):
        seg = a[max(0, i - w) : i + w]
        return math.sqrt(sum(x * x for x in seg) / len(seg))

    mid = rms(left, k) + rms(right, k)
    edge = rms(left, w) + rms(right, w)
    assert mid > 2 * edge and len(right) == n


@needs_ffmpeg
def test_master_hits_the_loudness_target(tmp_path):
    tr, data = _pass_motion()
    data["summary"] = {"rig": "vehicle", "size": 4.5}
    mpath = tmp_path / "m.motion.json"
    mpath.write_text(json.dumps(data))
    stats = sound.make(str(mpath), str(tmp_path / "s.wav"))
    assert stats["lufs"] == pytest.approx(-14.0, abs=1.0)
    assert stats["true_peak"] <= -0.5


# ---------------------------------------------------------------- stage and packs


def _project_at_build(tmp_path):
    p = project.new(str(tmp_path), "a car")
    for s in ("reference", "blockout", "looks"):
        project.skip(p, s, "test")
    project.set_candidates(p, "build", [{"id": "final", "blend": "b.blend"}])
    project.pick(p, "build", "final", "ok")
    return p


def test_animate_is_optional_until_it_has_candidates(tmp_path):
    p = _project_at_build(tmp_path)
    assert p["stage"] == "animate"
    project.require(p, "deliver")  # untouched: passed over
    assert "optional" in "\n".join(project.status_lines(p, "d"))
    project.set_candidates(
        p, "animate", [{"id": "calm", "blend": "c.blend"}, {"id": "normal", "blend": "n.blend"}]
    )
    with pytest.raises(project.GateError):
        project.require(p, "deliver")
    project.pick(p, "animate", "normal", "reads as a pass")
    assert project.latest_blend(p, "deliver") == "n.blend"
    assert "--film" in project.next_step(p, "d")


def test_a_new_build_clears_the_motion(tmp_path):
    p = _project_at_build(tmp_path)
    project.set_candidates(p, "animate", [{"id": "calm", "blend": "c.blend"}])
    project.pick(p, "animate", "calm", "x")
    project.set_candidates(p, "build", [{"id": "final", "blend": "b2.blend"}])
    assert p["stages"]["animate"] == {}


def test_baked_move_is_carried_by_its_own_frames():
    assert forge.resolve_carry("kling", None, "baked") == "pair"
    assert forge.resolve_carry("higgsfield", None, "baked") == "pair"
    assert forge.resolve_carry("reference", "guide", "baked") == "guide"
    with pytest.raises(SystemExit):
        forge.resolve_carry("higgsfield", "preset", "baked")


def test_baked_pack_holds_the_camera_and_keeps_the_timing():
    mapping = json.loads((SKILL / "presets/higgsfield_map.json").read_text(encoding="utf-8"))
    key, entry = pack.resolve("animated", mapping)
    assert key == "baked"
    preset, describe = pack.choose(entry, mapping, has_end=True)
    assert preset in mapping["hold_presets"] and not describe
    text = pack.prompt_text("a car", entry, "shape", "keyed", describe, [pack.BAKED_LINE])
    assert "already in the keyframes" in text and "do not speed up" in text


def test_director_cli_lists_the_animate_stage():
    director = _load("director")
    ap = director.parser()
    a = ap.parse_args(["animate", "--dir", "x", "--rig", "drone", "--path", "flyover"])
    assert a.variants == "calm,normal,aggressive" and a.camera == "keep"
    a = ap.parse_args(["deliver", "--dir", "x", "--film"])
    assert a.film and a.move is None and a.model is None
