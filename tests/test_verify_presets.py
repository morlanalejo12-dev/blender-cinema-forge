import datetime
import importlib.util
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILL = ROOT / ".claude/skills/blender-cinema"
spec = importlib.util.spec_from_file_location("vp", SKILL / "scripts/verify_presets.py")
vp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vp)
MAP = json.loads((SKILL / "presets/higgsfield_map.json").read_text(encoding="utf-8"))


def test_shipped_map_is_well_formed():
    assert vp.structure(MAP) == []


def test_missing_preset_is_reported():
    html = " ".join(e["preset"] for e in MAP["moves"].values() if e.get("preset"))
    assert vp.missing(MAP, html) == []
    assert vp.missing(MAP, html.replace("Lazy Susan", "")) == ["subject_turntable: Lazy Susan"]


def test_broken_alias_and_date():
    bad = json.loads(json.dumps(MAP))
    bad["aliases"]["spin"] = "nope"
    bad["moves"]["orbit"]["verified_at"] = "28/11/2026"
    errs = vp.structure(bad)
    assert "alias spin -> nope: no such move" in errs
    assert any(e.startswith("orbit: verified_at") for e in errs)


def test_stale_after_60_days():
    e = {"preset": "Dolly In", "verified_at": "2026-11-28"}
    assert vp.stale_warning(e, datetime.date(2027, 1, 27)) is None
    assert "61 days" in vp.stale_warning(e, datetime.date(2027, 1, 28))
    assert vp.stale_warning({"preset": None}, datetime.date(2030, 1, 1)) is None
