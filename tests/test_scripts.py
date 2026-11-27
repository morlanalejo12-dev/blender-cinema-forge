import importlib.util
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "enc", ROOT / ".claude/skills/blender-cinema/scripts/encode_delivery.py"
)
enc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(enc)


def test_pattern_keeps_shot_prefix_and_padding(tmp_path):
    (tmp_path / "S010_0001.exr").write_bytes(b"x")
    files = enc.frames(str(tmp_path))
    assert enc.frame_pattern(files) == "S010_%04d.exr"


def test_gaps_detected(tmp_path):
    for n in ("S010_0001.png", "S010_0003.png"):
        (tmp_path / n).write_bytes(b"x")
    assert enc.gaps(enc.frames(str(tmp_path))) == [3]


def test_master_is_prores_422hq():
    cmd = enc.build_cmd("f", "o.mov", 24, None, "master")
    assert "prores_ks" in cmd and "3" in cmd and "yuv422p10le" in cmd


def test_h264_faststart_high_profile():
    cmd = enc.build_cmd("f", "o.mp4", 24, "a.wav", "h264")
    assert "+faststart" in cmd and "libx264" in cmd and "320k" in cmd


def test_exr_gets_linear_tonemap():
    cmd = enc.build_cmd("f", "o.mp4", 24, None, "h264", "S%04d.exr", "exr")
    assert any("zscale" in c and "tonemap" in c for c in cmd)


def test_png_has_no_tonemap():
    cmd = enc.build_cmd("f", "o.mp4", 24, None, "h264", "S%04d.png", "png")
    assert not any("zscale" in c for c in cmd)


plan_spec = importlib.util.spec_from_file_location(
    "plan", ROOT / ".claude/skills/blender-cinema/scripts/plan.py"
)
plan = importlib.util.module_from_spec(plan_spec)
plan_spec.loader.exec_module(plan)


def _shots(*moves):
    return {
        "project": {"fps": 24},
        "shots": [
            {"id": f"S0{i}0", "duration_frames": 48, "lens": lens, "camera_move": move}
            for i, (lens, move) in enumerate(moves, 1)
        ],
    }


def test_plan_flags_same_lens_and_move():
    errs = plan.lint(_shots((35, "orbit"), (35, "orbit")))
    assert any("same lens and move" in e for e in errs)


def test_plan_flags_two_static_in_a_row():
    errs = plan.lint(_shots((35, "orbit"), (50, "static"), (85, "locked")))
    assert any("two static shots" in e for e in errs)


def test_plan_accepts_valid_shotlist():
    assert plan.lint(_shots((24, "crane_down"), (50, "static"), (85, "push_in"))) == []


def test_templates_pass_plan():
    for t in (ROOT / ".claude/skills/blender-cinema/templates").glob("*/shotlist.json"):
        assert plan.lint(json.loads(t.read_text(encoding="utf-8"))) == [], t.parent.name
