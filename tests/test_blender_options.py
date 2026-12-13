"""Two orbits of the demo jar, compared and packed, in Blender: BCF_BLENDER_TESTS=1 pytest tests/test_blender_options.py

The regressions this guards: the pack carries the camera of the option chosen, its upload
instructions name files that exist, and a second choice in the same folder leaves nothing of
the first one in the pack. A few minutes on a laptop CPU.
"""

import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".claude/skills/blender-cinema/scripts"
JAR = ROOT / "examples/jar"
sys.path.insert(0, str(SCRIPTS))

import blenderbin  # noqa: E402
import manifest  # noqa: E402

pytestmark = pytest.mark.skipif(
    os.environ.get("BCF_BLENDER_TESTS") != "1" or not blenderbin.find(),
    reason="set BCF_BLENDER_TESTS=1 and install Blender",
)

FAST = ["--engine", "eevee", "--samples", "4", "--preview-edge", "320"]
REQUEST = ["--subject", "a jar of marmalade", "--move", "orbit", "--model", "kling"]
REQUEST += ["--seconds", "10", "--lens", "35"]


def forge(*args):
    p = subprocess.run(
        [sys.executable, str(SCRIPTS / "forge.py"), *map(str, args)], capture_output=True, text=True
    )
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    return p.stdout


def forge_fails(*args):
    p = subprocess.run(
        [sys.executable, str(SCRIPTS / "forge.py"), *map(str, args)], capture_output=True, text=True
    )
    assert p.returncode != 0, p.stdout[-2000:]
    return p.stdout + p.stderr


def thumb(path):
    """Grey 48x27 of the picture below its caption band, as bytes."""
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-vf",
           "crop=iw:ih*0.8:0:ih*0.2,scale=48:27,format=gray", "-f", "rawvideo", "-"]  # fmt: skip
    return subprocess.run(cmd, capture_output=True, check=True).stdout


def distance(a, b):
    return sum(abs(x - y) for x, y in zip(thumb(a), thumb(b), strict=True)) / len(thumb(a))


def readme_files(pack):
    """Every file name the README tells the operator to use, backticked."""
    text = (pack / "README.md").read_text(encoding="utf-8")
    names = re.findall(r"`([\w./-]+\.(?:png|exr|mp4|txt|json|jpg|blend))`", text)
    return {n for n in names if "<" not in n}


def check_pack(pack, oid, options):
    opt = next(o for o in options["options"] if o["id"] == oid)
    record = json.loads((pack / "option.json").read_text())
    shot = json.loads((pack / "shot.json").read_text())
    assert record["id"] == oid and record["camera_path_sha256"] == opt["camera_path_sha256"]
    assert shot["declared"]["option"]["id"] == oid
    assert shot["declared"]["arc_deg"] == opt["arc_deg"]
    assert manifest.verify(str(pack), manifest.read(str(pack))) == []
    missing = [n for n in readme_files(pack) if not (pack / n).exists()]
    assert not missing, missing
    kling = json.loads((pack / "kling.json").read_text())
    assert (pack / kling["image_tail"]).exists() and kling["image_tail"].startswith("end_")
    starts = sorted(p.name for p in pack.glob("start_*.png"))
    assert len(starts) == 1 and f"`{starts[0]}` as the image" in (pack / "README.md").read_text()
    # the plate the model gets ends where the chosen preview ended, not where the other did
    end = pack / kling["image_tail"]
    cells = {o["id"]: pack / "options" / o["id"] / "end.png" for o in options["options"]}
    other = next(i for i in cells if i != oid)
    assert distance(end, cells[oid]) < distance(end, cells[other])
    return record


def test_two_orbits_of_the_jar_and_the_pack_of_the_one_chosen(tmp_path):
    out = tmp_path / "frasco"
    said = forge(*REQUEST, "--subject-file", JAR / "jar.glb", "--keep-visible", "label",
                 "--options", *FAST, "--out", out)  # fmt: skip
    data = json.loads((out / "options/options.json").read_text())
    a, b = data["options"]
    assert (a["id"], a["arc_deg"], b["id"], b["arc_deg"]) == ("A", 21, "B", 46)
    assert data["base"]["front"]["source"].startswith("label material")
    assert abs(data["base"]["front"]["azimuth_deg"] - 90) < 2  # the label faces +X
    assert data["shared"]["lens_mm"] == 35.0 and data["shared"]["frame_count"] == 240
    assert a["label_check"]["status"] == "kept" and b["label_check"]["status"] == "turns away"
    assert a["label_check"]["worst_ratio"] > b["label_check"]["worst_ratio"]
    assert "same start, lens 35 mm, 240 frames" in said and "--choose A|B" in said
    assert (out / "options/sheet.jpg").stat().st_size > 10_000
    # only cheap previews before the choice: no plates, masks, depth or clips anywhere
    made = {p.name for p in out.rglob("*") if p.is_file()}
    assert not {n for n in made if n.endswith(".mp4") or n.startswith(("mask_", "start_", "end_"))}

    forge("--out", out, "--choose", "A", "--engine", "eevee", "--samples", "4")
    first = check_pack(out, "A", data)
    end_a = (out / json.loads((out / "kling.json").read_text())["image_tail"]).read_bytes()

    forge("--out", out, "--choose", "b", "--engine", "eevee", "--samples", "4")
    check_pack(out, "B", data)
    assert (out / "end_0240.png").read_bytes() != end_a
    assert json.loads((out / ".bcf-previous/option.json").read_text()) == first
    assert sorted(p.name for p in out.glob("*.png")) == ["end_0240.png", "mask_0001.png",
                                                       "start_0001.png"]  # fmt: skip

    said = forge("--out", out, "--choose", "--engine", "eevee", "--samples", "4")
    assert "option B" in said  # the saved choice, no letter, no preview again
    check_pack(out, "B", data)

    forge(*REQUEST, "--subject-file", JAR / "jar.glb", "--keep-visible", "label", "--options",
          "--arcs", "15,40", *FAST, "--out", out)  # fmt: skip
    assert "no saved choice" in forge_fails("--out", out, "--choose")
    assert json.loads((out / "option.json").read_text())["id"] == "B"  # the pack is untouched


def test_a_jar_without_a_known_front_asks_for_it(tmp_path):
    glb = tmp_path / "plain.glb"
    subprocess.run([blenderbin.find(), "-b", "--factory-startup", "--python-exit-code", "1", "-P",
                    str(JAR / "make_jar.py"), "--", "--out", str(glb), "--no-label"],
                   capture_output=True, check=True)  # fmt: skip
    out = tmp_path / "liso"
    said = forge(*REQUEST, "--subject-file", glb, "--keep-visible", "label", "--options", *FAST,
                 "--out", out)  # fmt: skip
    data = json.loads((out / "options/options.json").read_text())
    assert data["base"]["front"] is None and data["orientation"] == "options/orientation.jpg"
    assert (out / "options/orientation.jpg").exists() and "--front +X|-X|+Y|-Y" in said
    assert {o["label_check"]["status"] for o in data["options"]} == {"not measured"}

    forge(*REQUEST, "--subject-file", glb, "--keep-visible", "label", "--front", "+X",
          "--options", *FAST, "--out", out)  # fmt: skip
    data = json.loads((out / "options/options.json").read_text())
    assert data["base"]["front"]["source"] == "--front" and data["orientation"] is None
    checks = [o["label_check"] for o in data["options"]]
    assert all("max_angle_deg" in c for c in checks)  # an angle, never a label measurement
    assert [c["end_angle_deg"] for c in checks] == pytest.approx([21, 46], abs=1)


def test_the_direct_flow_still_takes_one_known_orbit(tmp_path):
    out = tmp_path / "directo"
    forge(*REQUEST, "--arc", "-15", "--engine", "eevee", "--samples", "4", "--out", out)
    shot = json.loads((out / "shot.json").read_text())
    assert shot["declared"]["arc_deg"] == -15 and "option" not in shot["declared"]
    assert not (out / "options").exists() and not (out / "option.json").exists()
    assert "Camera option" not in (out / "README.md").read_text()
