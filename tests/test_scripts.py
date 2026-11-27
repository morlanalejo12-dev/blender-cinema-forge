import importlib.util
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
