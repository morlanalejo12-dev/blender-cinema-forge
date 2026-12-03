"""v1.7 Director mode: project gates, image measurements, critic, looks, sheets. No Blender."""

import importlib.util
import json
import math
import pathlib
import subprocess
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


project = _load("project")
imgstats = _load("imgstats")
critic = _load("critic")
contact_sheet = _load("contact_sheet")
lookdev = _load("lookdev")
reference = _load("reference")
blockout = _load("blockout")
asset_swap = _load("asset_swap")
director = _load("director")


def ffmpeg_image(path, src, vf=None, size="192x108"):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"{src}:s={size}"]
    if vf:
        cmd += ["-vf", vf]
    subprocess.run(cmd + ["-frames:v", "1", str(path)], check=True)
    return str(path)


@pytest.fixture
def images(tmp_path):
    flat = ffmpeg_image(tmp_path / "flat.png", "color=c=0x808080")
    # dark frame, bright box on the left third: contrast, separation, off-centre
    box = ffmpeg_image(
        tmp_path / "box.png",
        "color=c=0x101418",
        "drawbox=x=48:y=30:w=32:h=48:color=0xd09060:t=fill",
    )
    mask = ffmpeg_image(
        tmp_path / "mask.png", "color=c=black", "drawbox=x=48:y=30:w=32:h=48:color=white:t=fill"
    )
    two = ffmpeg_image(
        tmp_path / "two.png", "color=c=0x0000ff", "drawbox=x=0:y=0:w=96:h=108:color=0xff0000:t=fill"
    )
    return {"flat": flat, "box": box, "mask": mask, "two": two}


# ---------------------------------------------------------------- project gates


def test_project_stages_need_picks_in_order(tmp_path):
    p = project.new(str(tmp_path), "a vase", "quiet morning")
    with pytest.raises(project.GateError, match="needs reference first"):
        project.set_candidates(p, "blockout", [{"id": "A"}])
    project.skip(p, "reference", "no reference yet")
    project.set_candidates(p, "blockout", [{"id": "A", "blend": "a.blend"}, {"id": "B"}])
    with pytest.raises(project.GateError, match="needs blockout first"):
        project.require(p, "looks")
    with pytest.raises(project.GateError, match="say why"):
        project.pick(p, "blockout", "A", "  ")
    with pytest.raises(project.GateError, match="no candidate 'Z'"):
        project.pick(p, "blockout", "Z", "x")
    project.pick(p, "blockout", "a", "case does not matter")
    assert p["stage"] == "looks"
    assert project.latest_blend(p, "looks") == "a.blend"
    assert [h["event"] for h in p["history"]] == ["skip", "candidates", "pick"]


def test_new_candidates_reset_later_choices(tmp_path):
    p = project.new(str(tmp_path), "s")
    project.skip(p, "reference", "none")
    project.set_candidates(p, "blockout", [{"id": "A", "blend": "a"}])
    project.pick(p, "blockout", "A", "ok")
    project.set_candidates(p, "looks", [{"id": "warm", "blend": "w"}])
    project.pick(p, "looks", "warm", "ok")
    project.set_candidates(p, "blockout", [{"id": "B", "blend": "b"}])  # back to grey
    assert p["stages"]["looks"] == {} and p["stage"] == "blockout"
    assert p["stages"]["blockout"]["round"] == 2
    assert "pick --dir" in project.next_step(p, "D")


def test_project_save_load_and_version(tmp_path):
    p = project.new(str(tmp_path), "s", base_blend="base.blend")
    project.save(str(tmp_path), p)
    assert project.load(str(tmp_path))["base_blend"] == "base.blend"
    assert project.latest_blend(p, "looks") == "base.blend"  # nothing picked yet
    bad = json.loads((tmp_path / "project.json").read_text())
    bad["version"] = 99
    (tmp_path / "project.json").write_text(json.dumps(bad))
    with pytest.raises(project.GateError, match="version"):
        project.load(str(tmp_path))
    lines = project.status_lines(p, "D")
    assert lines[-1].startswith("next: director.py reference")


# ---------------------------------------------------------------- measurements


def test_value_and_palette(images):
    flat = imgstats.load(images["flat"])
    assert (flat.w, flat.h) == (96, 54)
    v = imgstats.value_stats(flat)
    assert v["contrast"] < 0.01 and 0.45 < v["mean"] < 0.55
    pal = imgstats.palette(imgstats.load(images["two"]), k=2)
    reds = sorted(pal, key=lambda e: -imgstats.rgb_from_hex(e["hex"])[0])
    assert imgstats.rgb_from_hex(reds[0]["hex"]) == pytest.approx((1, 0, 0), abs=0.02)  # yuv
    assert imgstats.rgb_from_hex(reds[1]["hex"]) == pytest.approx((0, 0, 1), abs=0.02)
    assert all(p["weight"] == pytest.approx(0.5, abs=0.03) for p in pal)
    assert imgstats.palette_distance(pal, pal) == 0
    assert imgstats.palette_spread(pal) > 100  # red vs blue: far apart in Lab


def test_mask_stats_finds_the_subject(images):
    img = imgstats.load(images["box"])
    ms = imgstats.mask_stats(img, imgstats.load(images["mask"], img.w, img.h))
    assert ms["coverage"] == pytest.approx(32 * 48 / (192 * 108), abs=0.01)
    assert ms["centroid"][0] == pytest.approx(64 / 192, abs=0.02)  # left third
    assert ms["thirds_distance"] < 0.02  # on the left third line
    assert ms["silhouette_value"] > 0.3


def test_lab_and_colour_helpers():
    assert imgstats.lab((1, 1, 1))[0] == pytest.approx(100, abs=0.1)
    assert imgstats.lab((0, 0, 0))[0] == pytest.approx(0, abs=0.1)
    assert imgstats.rgb_from_hex(imgstats.hex_color((1, 0.5, 0))) == pytest.approx(
        (1, 128 / 255, 0)
    )
    assert imgstats.percentile([0, 1, 2, 3, 4], 0.5) == 2
    assert imgstats.hist_distance([1, 0], [0, 1]) == 1


# ---------------------------------------------------------------- critic


def test_critic_flat_is_generic_and_designed_is_not(images):
    flat = critic.critique(images["flat"])
    designed = critic.critique(images["box"], images["mask"])
    assert flat["generic"] > 0.7 and flat["verdict"] == "revise"
    assert designed["generic"] < flat["generic"]
    assert "separation" in designed["terms"] and "separation" not in flat["terms"]
    assert any("tonal range" in n for n in flat["notes"])  # a concrete fix, not an adjective


def test_critic_reference_match(images, tmp_path):
    ref = reference.build(str(tmp_path / "ref"), [images["box"]], "")
    same = critic.critique(images["box"], images["mask"], ref)
    other = critic.critique(images["flat"], None, ref)
    assert same["ref_match"] > 0.9
    assert other["ref_match"] < same["ref_match"]
    assert any("than the reference" in n for n in other["notes"])


def test_critic_composition_only(images):
    c = critic.critique(images["box"], images["mask"], composition_only=True)
    assert set(c["terms"]) == {"separation", "placement"}
    assert critic.generic_score({"value": 1.0, "colour": 0.0}) == pytest.approx(
        0.15 / (0.15 + 0.20), abs=1e-3
    )


# ---------------------------------------------------------------- sheets


def test_contact_sheet_grid(images, tmp_path):
    meta = contact_sheet.build(
        [images["flat"], images["box"], images["two"]],
        str(tmp_path / "s.jpg"),
        ["A: it's, [odd]", "B", "C"],
        cols=2,
        cell_width=320,
    )
    assert meta["cell"] == [320, 180] and len(meta["cells"]) == 3
    assert contact_sheet.size(meta["sheet"]) == (640, 360)
    assert meta["cells"][2]["x"] == 0 and meta["cells"][2]["y"] == 180
    with pytest.raises(ValueError):
        contact_sheet.build([images["flat"]], str(tmp_path / "x.jpg"), ["a", "b"])


def test_side_by_side_takes_the_render_aspect(images, tmp_path):
    tall = ffmpeg_image(tmp_path / "tall.png", "color=c=red", size="100x300")
    meta = contact_sheet.side_by_side(tall, images["box"], str(tmp_path / "c.jpg"))
    assert meta["cell"] == [640, 360]


# ---------------------------------------------------------------- looks


def test_every_look_validates_and_is_distinct():
    names = lookdev.names()
    assert len(names) >= 8
    looks = [lookdev.load(n) for n in names]
    for a in looks:
        for b in looks:
            if a is not b:
                assert lookdev.similarity(a, b) < 0.6, (a["name"], b["name"])
    bad = dict(looks[0], lights={"key": {"kelvin": 1, "color": [1, 1, 1], "intensity": 1}})
    errs = lookdev.validate(bad)
    assert any("not both" in e for e in errs) and any("fill missing" in e for e in errs)


def test_suggest_matches_then_diverges():
    s = lookdev.suggest("un puerto industrial de noche con lluvia", None, 4)
    assert s[0]["name"] == "sodium_night"
    assert len({x["name"] for x in s}) == 4
    assert "wild card" in s[-1]["why"]
    assert lookdev.suggest("", None, 2)[0]["name"]  # no brief still gives options


def test_light_placement_is_camera_relative():
    center, cam = (0, 0, 0), (0, -10, 0)  # camera on -Y looking at +Y
    front, d = lookdev.placement(center, 1.0, cam, 0, 0)
    right, _ = lookdev.placement(center, 1.0, cam, 90, 0)
    back, _ = lookdev.placement(center, 1.0, cam, 180, 0)
    top, _ = lookdev.placement(center, 1.0, cam, 0, 90)
    assert d == 3.0
    assert front[1] == pytest.approx(-3) and right[0] == pytest.approx(3)  # frame right = +X
    assert back[1] == pytest.approx(3) and top[2] == pytest.approx(3)
    assert math.dist(front, center) == pytest.approx(3)


def test_kelvin_colour_direction():
    warm, cool = lookdev.kelvin_rgb(2000), lookdev.kelvin_rgb(10000)
    assert warm[0] > warm[2] and cool[2] > cool[0]


# ---------------------------------------------------------------- reference, blockout, swap


def test_reference_from_words_only(tmp_path):
    data = reference.build(str(tmp_path / "ref"), [], "golden sunset, nostalgic")
    assert data["images"] == [] and data["looks"][0]["name"] == "golden_hour"
    assert (tmp_path / "ref" / ".gitignore").read_text().strip().endswith("ref_*")
    with pytest.raises(ValueError):
        reference.build(str(tmp_path / "r2"), [], " ")


def test_merge_palettes_folds_near_duplicates():
    a = [{"hex": "#ff0000", "lab": [53, 80, 67], "weight": 1.0}]
    b = [{"hex": "#fe0101", "lab": [53, 79, 66], "weight": 1.0}]
    m = reference.merge_palettes([a, b])
    assert len(m) == 1 and m[0]["weight"] == 1.0


def test_blockout_compositions_cover_the_thirds():
    shifts = {c: v[5] for c, v in blockout.COMPOSITIONS.items()}
    assert shifts["A"] == 0 and shifts["B"] > 0 > shifts["C"]
    assert "left third" in blockout.describe("B") and "right third" in blockout.describe("C")


def test_credit_lines_are_written_once(tmp_path):
    out = str(tmp_path / "build" / "scene.blend")
    (tmp_path / "build").mkdir()
    asset_swap.write_credit(out, asset_swap.credit_line("car.glb", None, True))
    asset_swap.write_credit(out, asset_swap.credit_line("car.glb", "Car by X, CC BY 4.0", False))
    text = (tmp_path / "build" / "CREDITS.md").read_text()
    assert text.count("car.glb") == 1 and "CC BY 4.0" in text and "UNKNOWN" not in text


def test_director_cli_has_every_stage(tmp_path):
    ap = director.parser()
    for cmd in ("init", "reference", "blockout", "looks", "build", "deliver", "pick", "skip"):
        assert ap.parse_args(
            [cmd, "--dir", "x"]
            + (["--subject", "s"] if cmd == "init" else [])
            + (["--stage", "looks", "--choice", "a", "--why", "w"] if cmd == "pick" else [])
            + (["--stage", "looks", "--why", "w"] if cmd == "skip" else [])
        ).fn
    d = tmp_path / "p"
    p = project.new(str(d), "s")
    project.skip(p, "reference", "none")
    project.set_candidates(p, "blockout", [{"id": "A", "blend": "a"}])
    project.save(str(d), p)
    director.cmd_pick(
        ap.parse_args(
            ["pick", "--dir", str(d), "--stage", "blockout", "--choice", "A", "--why", "w"]
        )
    )
    assert project.load(str(d))["stage"] == "looks"
