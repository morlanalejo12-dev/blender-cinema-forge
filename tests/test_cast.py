import pathlib
import sys

import pytest

sys.path.insert(
    0, str(pathlib.Path(__file__).resolve().parents[1] / ".claude/skills/blender-cinema/scripts")
)
import cast  # noqa: E402

DATA = {
    "aspect": "9:16",
    "environment": {"label": "a sushi bar", "refs": 2},
    "cast": [
        {"id": "chef", "label": "the head chef", "prefix": "CHEF", "color": "red"},
        {"id": "katana", "label": "the katana", "prefix": "KATANA", "kind": "prop"},
        {
            "id": "guests",
            "label": "the guests",
            "prefix": "GUEST",
            "ref": False,
            "describe": "diners",
        },
    ],
}


def test_numbering_and_colours():
    p = cast.plan(DATA)
    assert [i["n"] for i in p["images"]] == [1, 2, 3, 4]  # 2 environment, then cast with a ref
    chef, katana, guests = p["cast"]
    assert (chef["color"], chef["image"]) == ("red", 3)
    assert (katana["color"], katana["image"]) == ("yellow", 4)  # first free colour
    assert guests["image"] is None and guests["color"] == "blue"
    assert len({m["hex"] for m in p["cast"]}) == 3


def test_prompt_maps_colours():
    s = cast.seedance(cast.plan(DATA), 25.2)
    assert "The red figure is the head chef from image 3." in s["prompt"]
    assert "The blue figure is the guests: diners." in s["prompt"]
    assert "images 1-2" in s["prompt"]
    assert s["duration"] == 26 and s["aspect_ratio"] == "9:16" and len(s["image_urls"]) == 4


def test_rejects_bad_input():
    with pytest.raises(SystemExit):
        cast.plan(dict(DATA, cast=[{"id": "a", "prefix": "A", "label": "a", "color": "pink"}]))
    with pytest.raises(SystemExit):
        cast.plan(dict(DATA, cast=[{"id": "a", "prefix": "A", "label": "a"}] * 2))


def test_linear_colour():
    assert cast.srgb_to_linear("#FFFFFF") == [1.0, 1.0, 1.0]
    assert cast.srgb_to_linear("#000000") == [0.0, 0.0, 0.0]
