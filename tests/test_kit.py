import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/blender-cinema/scripts"))
import kit  # noqa: E402


def project():
    return kit.load(ROOT / "examples/blockouts/calving.json")


def test_prompt_structure():
    p = project()
    v = kit.video_prompt(p)
    assert v.startswith("Create photorealistic live-action footage of a lone sea kayaker")
    assert "@calving as the camera" in v and "no cuts" in v
    assert "Show exactly one kayaker." in v  # character-sheet rule
    assert "@GlacierFace and @GlacierAerial as appearance references for one location" in v
    assert v.index("Follow the reference camera's opening aerial descent") < v.index("Sound:")
    assert "the bank into side tracking" in v


def test_cuts_and_audio_switches():
    p = project()
    p["cuts"], p["audio"] = True, False
    v = kit.video_prompt(p)
    assert "Keep every cut" in v and "Sound:" not in v
    assert "audio OFF" in kit.cowork(p)


def test_colour_key_paragraph():
    p = project()
    p["colour_key"] = [{"colour": "blue", "what": "the defender", "tag": "Kayaker"}]
    assert "The blue shapes are the defender from @Kayaker." in kit.video_prompt(p)


def test_rejects_long_clip(tmp_path):
    bad = json.loads((ROOT / "examples/blockouts/calving.json").read_text(encoding="utf-8"))
    bad["seconds"] = 45
    f = tmp_path / "p.json"
    f.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(SystemExit):
        kit.load(f)


def test_files_written(tmp_path, monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        ["kit.py", str(ROOT / "examples/blockouts/calving.json"), "--out", str(tmp_path)],
    )
    kit.main()
    for name in ("GUION.md", "PROMPTS.md", "COWORK.md"):
        assert (tmp_path / name).stat().st_size > 200
    assert "| 0–3 |" in (tmp_path / "GUION.md").read_text(encoding="utf-8")
