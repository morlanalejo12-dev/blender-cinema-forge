import importlib.util
import json
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILL = ROOT / ".claude/skills/blender-cinema"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SKILL / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


lint_mod = _load("plate_lint")
pack = _load("pack_shot")
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def _plate(tmp_path, name, size, color, box=None):
    vf = f"drawbox=x=iw*0.35:y=ih*0.3:w=iw*0.3:h=ih*0.4:color={box}:t=fill" if box else "null"
    out = tmp_path / name
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s={size}",
            "-frames:v",
            "1",
            "-vf",
            vf,
            str(out),
        ],
        check=True,
    )
    return str(out)


@needs_ffmpeg
def test_invalid_aspect_fails(tmp_path):
    fails, _, _ = lint_mod.lint(_plate(tmp_path, "a.png", "2000x1000", "0x404040", "0xc8c8c8"))
    assert any("aspect" in f for f in fails)


@needs_ffmpeg
def test_small_resolution_fails(tmp_path):
    fails, _, _ = lint_mod.lint(_plate(tmp_path, "s.png", "960x540", "0x404040", "0xc8c8c8"))
    assert any("long edge" in f for f in fails)


@needs_ffmpeg
def test_burned_plate_fails(tmp_path):
    fails, _, _ = lint_mod.lint(_plate(tmp_path, "b.png", "2048x1152", "white"))
    assert any("YAVG" in f for f in fails) and any("clipped" in f for f in fails)


@needs_ffmpeg
def test_good_plate_passes(tmp_path):
    fails, _, stats = lint_mod.lint(_plate(tmp_path, "g.png", "2048x1152", "0x404040", "0xc8c8c8"))
    assert fails == [] and stats["aspect"] == "16:9"


def test_every_move_has_a_map_entry():
    mapping = json.loads((SKILL / "presets/higgsfield_map.json").read_text(encoding="utf-8"))
    moves = set()
    for t in (SKILL / "templates").glob("*/shotlist.json"):
        moves |= {s["camera_move"] for s in json.loads(t.read_text(encoding="utf-8"))["shots"]}
    moves |= set(lint_mod.EXIT_MOVES)
    for m in sorted(moves):
        key, entry = pack.resolve(m, mapping)
        assert {"preset", "air", "direction", "verified"} <= set(entry), m


def test_no_preset_claims_verification():
    mapping = json.loads((SKILL / "presets/higgsfield_map.json").read_text(encoding="utf-8"))
    assert not any(e["verified"] for e in mapping["moves"].values())


def test_prompt_has_no_scale_change_line_and_no_style_words():
    _, entry = pack.resolve("orbit")
    text = pack.prompt_text("a glass bottle", entry, "label, cap", "slow")
    assert "No change of scale" in text and "Keep identical: label, cap." in text
    assert not re.search(r"cinematic|epic|stunning|beautiful", text, re.I)
