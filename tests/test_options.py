"""Camera options (forge.py --options / --choose): arcs, words, label check, saved choice.

Pure Python. The Blender run of the same flow is tests/test_blender_options.py.
"""

import json
import math
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".claude/skills/blender-cinema/scripts"
sys.path.insert(0, str(SCRIPTS))

import forge  # noqa: E402
import move  # noqa: E402
import options  # noqa: E402
import pack_shot  # noqa: E402

CAM, TARGET = (0.0, -4.0, 1.0), (0.0, 0.0, 1.0)


# ---------------------------------------------------------------- arcs and limits


def test_default_arcs_are_two_slow_orbits_far_apart():
    limit = options.orbit_limit(10, 36, 35)  # Kling 10 s at 35 mm
    assert limit == pytest.approx(move.max_arc(10, 36, 35))  # the limit move.py enforces
    short, wide = options.default_arcs(limit)
    assert (short, wide) == (21, 46)
    assert short < wide <= limit and wide - short >= 20
    with pytest.raises(SystemExit, match="too small"):
        options.default_arcs(3)


def test_parse_arcs_checks_count_sign_and_limit():
    assert options.parse_arcs("20, 45") == [20, 45]
    assert options.parse_arcs("12.5,30") == [12.5, 30]
    for bad in ("30", "20,20", "-10,20", "0,20", "200,20", "a,b", "1,2,3,4,5"):
        with pytest.raises(SystemExit):
            options.parse_arcs(bad)
    with pytest.raises(SystemExit, match="slow-orbit limit"):
        options.parse_arcs("20,60", limit=51.84)
    assert options.parse_arcs("20,60", limit=51.84, allow_fast=True) == [20, 60]


def test_words_match_the_way_the_camera_really_goes():
    """A positive arc is counter-clockwise from above, and move.py puts the camera on its right."""
    loc, _, _ = move.pose("orbit", 1, CAM, TARGET, 35, arc=options.signed(30, "ccw"))
    assert loc[0] > 0  # looking down +Y from -Y: +X is the camera's right
    assert "counter-clockwise" in options.describe(30) and "right" in options.describe(30)
    loc, _, _ = move.pose("orbit", 1, CAM, TARGET, 35, arc=options.signed(30, "cw"))
    assert loc[0] < 0
    words = options.describe(-30)
    assert words.startswith("orbit 30° clockwise") and "left" in words
    assert options.short_caption("B", -46) == "B · orbit 46° clockwise (camera moves left)"


def test_azimuth_axes_and_front_parsing():
    assert options.azimuth((0, -1)) == pytest.approx(0)  # where build_scene puts the camera
    assert options.azimuth((1, 0)) == pytest.approx(90)
    for deg in (-90, 0, 37, 180):
        x, y = options.from_azimuth(deg)
        assert (options.azimuth((x, y)) - deg + 180) % 360 - 180 == pytest.approx(0, abs=1e-9)
    assert options.parse_front("+x") == 90 and options.parse_front("-Y") == 0
    assert options.parse_front("auto") == "auto" and options.parse_front("200") == 200
    with pytest.raises(SystemExit):
        options.parse_front("left")
    assert options.side_name(90) == "+X" and options.side_name(45) == "45 deg"


def test_sample_frames_hold_start_middle_and_end():
    frames = options.sample_frames(1, 240)
    assert frames[0] == 1 and frames[-1] == 240 and 120 in frames
    assert len(frames) >= options.SAMPLES - 1


def test_path_fingerprint_sees_one_changed_frame():
    rows = [{"frame": f, "c2w": [[1, 0, 0, f / 10]] * 4, "lens": 35.0} for f in range(1, 49)]
    same = json.loads(json.dumps(rows))
    assert options.path_sha(rows) == options.path_sha(same)
    same[30]["c2w"][0][3] += 0.0001
    assert options.path_sha(rows) != options.path_sha(same)


# ---------------------------------------------------------------- the label check, honestly


def samples(*ratios):
    return [
        {"frame": 1 + i * 30, "ratio": r, "angle_deg": i * 5.0, "checked": "printed mark"}
        for i, r in enumerate(ratios)
    ]


def test_label_kept_or_turned_away():
    kept = options.label_verdict(samples(1.0, 0.95, 0.85))
    assert kept["status"] == "kept" and kept["worst_ratio"] == 0.85 and kept["end_ratio"] == 0.85
    away = options.label_verdict(samples(1.0, 0.8, 0.57))
    assert away["status"] == "turns away" and away["worst_frame"] == 61
    assert options.label_verdict(samples(1.0, 0.57), minimum=0.5)["status"] == "kept"


def test_the_check_never_claims_legibility():
    for check in (
        options.label_verdict(samples(1.0, 0.9)),
        options.front_verdict([{"frame": 1, "angle_deg": 0}, {"frame": 240, "angle_deg": 21}]),
    ):
        assert "readable" not in json.dumps(check) and "legible" not in json.dumps(check)
    assert "legibility is judged by eye" in options.label_verdict(samples(1.0, 0.9))["what"]
    unknown = options.check({"label_samples": None, "front_angles": None})
    assert unknown["status"] == "not measured" and "--front" in unknown["why"]


def test_front_without_label_is_an_angle_check():
    angles = [{"frame": 1, "angle_deg": 0.0}, {"frame": 240, "angle_deg": 46.0}]
    got = options.check({"label_samples": None, "front_angles": angles})
    assert got["status"] == "kept" and got["end_angle_deg"] == 46.0
    angles[-1]["angle_deg"] = 75.0
    assert options.check({"front_angles": angles})["status"] == "turns away"
    with_label = {"label_samples": samples(1.0, 0.5), "front_angles": angles}
    assert options.check(with_label)["status"] == "turns away" and "worst_ratio" in options.check(
        with_label
    )


def test_options_must_share_start_lens_and_length():
    start = [[1, 0, 0, 0], [0, 0, -1, -4], [0, 1, 0, 1], [0, 0, 0, 1]]
    a = {"id": "A", "start_c2w": start, "lens_mm": 35.0, "frame_count": 240}
    b = dict(a, id="B")
    assert options.check_shared([a, b])["lens_mm"] == 35.0
    for change in (
        {"lens_mm": 50.0},
        {"frame_count": 120},
        {"start_c2w": [[1, 0, 0, 0.01], *start[1:]]},
    ):
        with pytest.raises(SystemExit, match="do not share"):
            options.check_shared([a, dict(b, **change)])


def test_check_words_say_what_was_measured():
    away = forge.check_words(options.label_verdict(samples(1.0, 0.57)))
    assert away.startswith("label turns away: the printed mark keeps 57%") and "minimum 75%" in away
    unknown = forge.check_words(options.label_verdict(None))
    assert unknown.startswith("label not measured")


# ---------------------------------------------------------------- saved choice and reruns


def preview_run(folder, run_id="r1"):
    data = {
        "schema": options.SCHEMA,
        "run_id": run_id,
        "sheet": "options/sheet.jpg",
        "options": [
            {"id": "A", "arc_deg": 21.0, "camera_path_sha256": "a" * 64},
            {"id": "B", "arc_deg": 46.0, "camera_path_sha256": "b" * 64},
        ],
    }
    (folder / options.FOLDER).mkdir(parents=True, exist_ok=True)
    (folder / options.FOLDER / options.OPTIONS).write_text(json.dumps(data))
    return data


def test_choice_is_saved_and_continues_later(tmp_path):
    data = preview_run(tmp_path)
    assert options.load(str(tmp_path)) == data
    with pytest.raises(SystemExit, match="no saved choice"):
        options.saved_choice(str(tmp_path), data)
    got = options.save_choice(str(tmp_path), data, "B")
    assert got["arc_deg"] == 46.0 and got["camera_path_sha256"] == "b" * 64
    assert options.saved_choice(str(tmp_path), options.load(str(tmp_path))) == "B"
    with pytest.raises(SystemExit, match="choose one of"):
        options.pick(data, "C")


def test_a_choice_from_an_earlier_preview_is_refused(tmp_path):
    options.save_choice(str(tmp_path), preview_run(tmp_path, "old"), "A")
    newer = preview_run(tmp_path, "new")
    with pytest.raises(SystemExit, match="earlier preview"):
        options.saved_choice(str(tmp_path), newer)


def test_load_refuses_missing_or_foreign_files(tmp_path):
    with pytest.raises(SystemExit, match="run forge.py --options first"):
        options.load(str(tmp_path))
    (tmp_path / options.FOLDER).mkdir()
    (tmp_path / options.FOLDER / options.OPTIONS).write_text('{"schema": "x"}')
    with pytest.raises(SystemExit, match="schema"):
        options.load(str(tmp_path))


def test_a_new_preview_replaces_the_old_one_whole(tmp_path):
    dest = tmp_path / options.FOLDER
    (dest / "C").mkdir(parents=True)  # an old run with three options
    (dest / "C" / "option.json").write_text("{}")
    stage = tmp_path / "stage"
    (stage / "A").mkdir(parents=True)
    options.publish(str(stage), str(dest))
    assert sorted(p.name for p in dest.iterdir()) == ["A"]
    assert (tmp_path / ".bcf-options-previous" / "C" / "option.json").exists()
    assert not stage.exists()


# ---------------------------------------------------------------- the pack's words


def test_kling_names_the_end_plate_it_ships():
    req, describe = pack_shot.kling_request("orbit", True, end_file="end_0240.png")
    assert req["image_tail"] == "end_0240.png" and not describe
    assert set(req) == {"image_tail", "_note"}  # documented fields only


def test_pack_readme_names_the_option(tmp_path):
    assert pack_shot.option_section(str(tmp_path)) == ""
    record = {
        "id": "A",
        "arc_deg": 21.0,
        "direction": "ccw",
        "description": options.describe(21),
        "label_check": options.label_verdict(samples(1.0, 0.9, 0.85)),
        "camera_path_sha256": "c" * 64,
        "options_run": "0123456789abcdef",
        "sheet": "options/sheet.jpg",
    }
    (tmp_path / "option.json").write_text(json.dumps(record))
    text = pack_shot.option_section(str(tmp_path))
    assert "## Camera option A" in text and "Orbit 21° counter-clockwise" in text
    assert "`options/sheet.jpg`" in text and "--choose" in text and "cccccccccccc" in text
    assert "judged by eye" in text and "readable" not in text


# ---------------------------------------------------------------- forge flags


def run_forge(monkeypatch, *args):
    monkeypatch.setattr(forge.blenderbin, "require", lambda: "blender")
    monkeypatch.setattr(sys, "argv", ["forge.py", "--no-preflight", *map(str, args)])
    return forge.main()


@pytest.mark.parametrize(
    "args,message",
    [
        (["--move", "dolly_in", "--options"], "compares orbits"),
        (["--move", "orbit", "--options", "--arc", "20"], "--arc is a single orbit"),
        (["--move", "orbit", "--options", "--carry", "preset"], "baked camera"),
        (["--move", "orbit", "--options", "--arcs", "20"], "2 to 4"),
        (["--move", "orbit", "--options", "--front", "left"], "--front"),
        (["--move", "orbit", "--arcs", "20,45"], "only with --options"),
        (["--move", "orbit", "--keep-visible", "label"], "only with --options"),
        (["--move", "dolly_in", "--arc", "20"], "--arc works with"),
        (["--move", "orbit", "--options", "--choose", "A"], "not with it"),
    ],
)
def test_forge_stops_before_rendering(monkeypatch, tmp_path, args, message):
    base = ["--subject", "a jar", "--model", "kling", "--out", tmp_path / "p"]
    with pytest.raises(SystemExit) as e:
        run_forge(monkeypatch, *base, *args)
    assert message in str(e.value)
    assert not (tmp_path / "p" / options.FOLDER).exists()


def test_choose_without_a_preview_says_what_to_run(monkeypatch, tmp_path):
    with pytest.raises(SystemExit, match="--options first"):
        run_forge(monkeypatch, "--out", tmp_path, "--choose", "A")
    preview_run(tmp_path)
    with pytest.raises(SystemExit, match="no saved choice"):
        run_forge(monkeypatch, "--out", tmp_path, "--choose")


def test_choose_refuses_a_changed_option_scene(monkeypatch, tmp_path):
    data = preview_run(tmp_path)
    data["options"][0]["scene_move_sha256"] = "0" * 64
    (tmp_path / "options" / "options.json").write_text(json.dumps(data))
    (tmp_path / "options" / "A").mkdir()
    (tmp_path / "options" / "A" / "scene_move.blend").write_bytes(b"edited")
    with pytest.raises(SystemExit, match="missing or changed"):
        run_forge(monkeypatch, "--out", tmp_path, "--choose", "a")


def test_the_orbit_limit_follows_the_lens():
    assert options.orbit_limit(10, 36, 85) < options.orbit_limit(10, 36, 35)
    assert options.orbit_limit(10, 36, 35) == pytest.approx(2 * options.orbit_limit(5, 36, 35))
    assert math.isclose(options.orbit_limit(10, 36, 35), 51.84, abs_tol=0.01)
