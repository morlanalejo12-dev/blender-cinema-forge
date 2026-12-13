import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".claude/skills/blender-cinema/scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


intake = _load("intake")
budget = _load("budget")
build = _load("build_scene")


def test_intake_defaults_from_flags():
    brief = intake.build({"subject": "a glass bottle"})
    assert brief["purpose"] == "hero" and brief["archetype"] == "portrait_stage"
    assert brief["move"] == "no movement" and brief["aspect"] == "16:9" and brief["duration_s"] == 5
    assert brief["keep"] == "geometry and light" and brief["brand"] == {"colors": [], "text": ""}
    assert intake.validate(brief) == []


def test_interior_brief_matches_schema_and_scene():
    brief = intake.build({"subject": "a corridor", "purpose": "interior"})
    assert brief["archetype"] == "interior_corridor"
    assert intake.validate(brief) == []


def test_intake_dont_know_applies_default():
    brief = intake.build({"subject": "a lamp", "purpose": "don't know", "aspect": "no sé"})
    assert brief["purpose"] == "hero" and brief["aspect"] == "16:9"


def test_intake_never_asks_what_the_brief_has():
    asked = []
    brief = intake.build(
        {"subject": "a car", "purpose": "packshot", "move": "Dolly In"},
        ask=lambda q, o, d: asked.append(q) or "",
    )
    assert not any("subject" in q or "shot for" in q or "model do" in q for q in asked)
    assert brief["archetype"] == "product_void" and brief["move"] == "Dolly In"


def test_intake_rejects_unverified_preset_with_options():
    with pytest.raises(SystemExit, match="not a verified preset"):
        intake.build({"subject": "a car", "move": "Moonwalk"})


def test_intake_subject_has_no_default():
    with pytest.raises(SystemExit, match="subject has no default"):
        intake.build({})


def test_brief_schema_catches_bad_values():
    errs = intake.validate(
        {
            "subject": "x",
            "purpose": "nope",
            "move": "Static",
            "aspect": "3:2",
            "duration_s": 99,
            "keep": "all",
            "brand": {},
            "archetype": "product_void",
        }
    )
    assert len(errs) == 4


def test_budget_over_cap_fails():
    errs = budget.check_budget("product_void", objects=5, materials=4, lights=3)
    assert len(errs) == 2 and "remove or merge" in errs[0]


def test_budget_textures_and_scatter_fail():
    errs = budget.check_budget("abstract_loop", 3, 2, 2, textures=1, forbidden=["GROUND.DISPLACE"])
    assert len(errs) == 2


def test_value_contrast_rule():
    assert budget.check_layers({"bg": (0.1,) * 3, "mid": (0.12,) * 3, "subject": (0.8,) * 3})
    assert budget.value((1, 1, 1)) == pytest.approx(1.0)


def test_every_archetype_has_a_builder_and_a_readable_palette():
    assert set(budget.ARCHETYPES) == set(build.PALETTE) == set(build.BUILDERS)
    for name, layers in build.PALETTE.items():
        assert budget.check_layers(layers) == [], name


def test_intake_archetypes_exist():
    schema = json.loads(
        (ROOT / ".claude/skills/blender-cinema/assets/brief.schema.json").read_text()
    )
    assert (
        set(intake.ARCHETYPE.values())
        <= set(schema["properties"]["archetype"]["enum"])
        == set(budget.ARCHETYPES)
    )


def test_example_briefs_match_the_scene_and_upload_prompt():
    for name, archetype in (
        ("bottle", "product_void"),
        ("lighthouse", "landscape_layer"),
        ("corridor", "interior_corridor"),
    ):
        pack = ROOT / "examples/results" / name / "pack"
        brief = json.loads((pack / "brief.json").read_text())
        assert intake.validate(brief) == []
        assert brief["archetype"] == intake.ARCHETYPE[brief["purpose"]] == archetype
        prompt = (pack / "prompt.txt").read_text()
        assert brief["subject"] in prompt and brief["keep"] in prompt
        assert "No change of scale" not in prompt
