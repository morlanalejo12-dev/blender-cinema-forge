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


def _plate(tmp_path, name, size, color, box=None, big=False):
    geo = "x=iw*0.25:y=ih*0.2:w=iw*0.5:h=ih*0.6" if big else "x=iw*0.35:y=ih*0.3:w=iw*0.3:h=ih*0.4"
    vf = f"drawbox={geo}:color={box}:t=fill" if box else "null"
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
        assert {"preset", "margin", "direction", "verified"} <= set(entry), m


def test_map_only_holds_verified_names_or_prompt_only():
    mapping = json.loads((SKILL / "presets/higgsfield_map.json").read_text(encoding="utf-8"))
    for move, e in mapping["moves"].items():
        if e["preset"] is None:
            assert e["mode"] == "prompt_only" and not e["verified"], move
        else:
            assert e["verified"] and e["source"].startswith("https://") and e["verified_at"], move
            assert e["library"], move


def test_prompt_preserves_physical_proportions_and_explicit_keep_fields():
    _, entry = pack.resolve("orbit")
    text = pack.prompt_text("a glass bottle", entry, "label, cap", "slow")
    assert "No change of scale" not in text and "scale change" not in pack.NEGATIVE
    assert "physical proportions" in text and "Keep identical: label, cap." in text
    assert not re.search(r"cinematic|epic|stunning|beautiful", text, re.I)


@needs_ffmpeg
def test_packshot_on_black_passes_packshot_fails_plate(tmp_path):
    img = _plate(tmp_path, "k.png", "2048x1152", "black", "0xb4b4b4", big=True)
    assert lint_mod.lint(img, profile="packshot")[0] == []
    assert any("crushed" in f for f in lint_mod.lint(img, profile="plate")[0])


@needs_ffmpeg
def test_center_crop_catches_burned_subject_on_dark_background(tmp_path):
    img = _plate(tmp_path, "h.png", "2048x1152", "black", "white", big=True)
    fails = lint_mod.lint(img, profile="packshot")[0]
    assert any("clipped" in f for f in fails)


def test_baked_moves_have_a_verified_hold_preset():
    mapping = json.loads((SKILL / "presets/higgsfield_map.json").read_text(encoding="utf-8"))
    verified = {e["preset"] for e in mapping["moves"].values() if e["verified"]}
    assert mapping["hold_presets"] and set(mapping["hold_presets"]) <= verified
    for move, e in mapping["moves"].items():
        assert e["applies_when"] in {"baked_move", "static_plate"}, move


def test_never_two_moves():
    mapping = json.loads((SKILL / "presets/higgsfield_map.json").read_text(encoding="utf-8"))
    _, orbit = pack.resolve("orbit", mapping)
    preset, describe = pack.choose(orbit, mapping, has_end=True)
    assert preset == "Static" and not describe
    text = pack.prompt_text("a bottle", orbit, "label", "slow", describe)
    assert "orbits" not in text and "no camera motion" in text
    assert pack.choose(orbit, mapping, has_end=False) == ("360 Orbit", True)
