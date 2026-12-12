import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".claude/skills/blender-cinema/scripts"
sys.path.insert(0, str(SCRIPTS))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


submit = _load("submit")
collect = _load("collect")
pack_shot = _load("pack_shot")


def _pack(tmp_path, model):
    p = tmp_path / "pack"
    p.mkdir()
    still = {"shot": "S010", "files": {"start": "start_0001.png", "end": "end_0120.png"}}
    (p / "still.json").write_text(json.dumps(still))
    (p / "prompt.txt").write_text("a glass bottle.\n")
    (p / "negative.txt").write_text("morphing\n")
    if model == "reference":
        (p / "seedance.json").write_text(json.dumps(pack_shot.seedance_request(5, "16:9")))
    if model == "kling":
        (p / "kling.json").write_text(json.dumps({"image_tail": "end plate", "_note": "pro"}))
    if model == "higgsfield":
        (p / "preset.txt").write_text("360 Orbit\n")
    return p


def test_model_is_read_from_the_pack_files(tmp_path):
    for model in ("reference", "kling", "higgsfield", "generic"):
        d = tmp_path / model
        d.mkdir()
        assert submit.model_of(str(_pack(d, model))) == model


def test_seedance_body_drops_notes_and_fills_urls(tmp_path):
    p = str(_pack(tmp_path, "reference"))
    body = submit.seedance_body(p, "https://x/guide.mp4", "https://x/f.png")
    assert not [k for k in body if k.startswith("_")]
    assert body["video_urls"] == ["https://x/guide.mp4"] and body["prompt"] == "a glass bottle."
    assert body["duration"] == 5
    c = submit.curl(body)
    assert submit.API in c and "Authorization: Key ${HF_API_KEY_ID}:${HF_API_KEY_SECRET}" in c


def test_higgsfield_instructions_match_inputs_and_preset(tmp_path):
    pack = _pack(tmp_path, "higgsfield")
    (pack / "preset.txt").write_text("Static")
    files = {"start": "a.png", "end": "b.png"}
    text = "\n".join(submit.instructions(str(pack), "higgsfield", {"files": files}))
    assert "`a.png` first and `b.png` last" in text and "preset `Static`" in text
    del files["end"]
    (pack / "preset.txt").write_text("none")
    text = "\n".join(submit.instructions(str(pack), "higgsfield", {"files": files}))
    assert "Upload `a.png` as the image" in text and "Leave the preset empty" in text


def test_reference_uses_existing_appearance_frame(tmp_path):
    pack = _pack(tmp_path, "reference")
    meta = json.loads((pack / "still.json").read_text())
    assert "Make a photoreal version" in " ".join(submit.instructions(pack, "reference", meta))
    (pack / "look.png").touch()
    assert "Review `look.png`" in " ".join(submit.instructions(pack, "reference", meta))


def test_kling_has_fields_but_no_curl(tmp_path):
    p = str(_pack(tmp_path, "kling"))
    text = "\n".join(submit.instructions(p, "kling", json.load(open(f"{p}/still.json"))))
    assert "image_tail" in text and "curl" not in text.replace("no curl", "")


def test_row_from_notes_and_readme_replace(tmp_path):
    d = tmp_path / "bottle"
    d.mkdir()
    (d / "notes.md").write_text("model: Seedance 2.5\ncredits: 30\nverdict: pack won\n")
    (d / "with-pack_contact.jpg").write_bytes(b"x")
    line = collect.row(str(d))
    assert line == (
        "| bottle | Seedance 2.5 | 30 | ![with-pack](bottle/with-pack_contact.jpg) "
        "| TODO(human) | pack won |"
    )
    readme = tmp_path / "README.md"
    readme.write_text("| subject | a |\n| --- | --- |\n| bottle | TODO(human) |\n")
    collect.replace_row(str(readme), line)
    assert readme.read_text().splitlines()[2] == line
