"""Checks that need Blender and a minute or more: BCF_BLENDER_TESTS=1 pytest tests/test_blender_control.py"""

import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".claude/skills/blender-cinema/scripts"
sys.path.insert(0, str(SCRIPTS))

import blenderbin  # noqa: E402
import compare  # noqa: E402
import guide  # noqa: E402
import guide_check  # noqa: E402
import manifest  # noqa: E402
import videoio  # noqa: E402

pytestmark = pytest.mark.skipif(
    os.environ.get("BCF_BLENDER_TESTS") != "1" or not blenderbin.find(),
    reason="set BCF_BLENDER_TESTS=1 and install Blender",
)

# an asymmetric white subject, a red pillar behind it and a camera looking down +Y
SCENE = """
import bpy, sys
out, bg, x, res = sys.argv[-4], float(sys.argv[-3]), float(sys.argv[-2]), sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def mat(name, rgb):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*rgb, 1)
    return m
def box(name, loc, size, rgb):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.view_layer.objects.active
    o.name, o.scale = name, size
    o.data.materials.append(mat(name, rgb))
    return o
box("SUBJECT_body", (x, 0, 1), (0.5, 0.5, 0.8), (0.9, 0.9, 0.9))
box("SUBJECT_nose", (x + 0.35, 0, 1.2), (0.3, 0.15, 0.15), (0.9, 0.9, 0.9))
box("PILLAR", (1.2, 4, 1), (0.3, 0.3, 4), (0.9, 0.02, 0.02))
w = bpy.data.worlds.new("W")
w.use_nodes = True
next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs["Color"].default_value = (bg, bg, bg, 1)
sc.world = w
sun = bpy.data.objects.new("SUN", bpy.data.lights.new("SUN", "SUN"))
sc.collection.objects.link(sun)
cd = bpy.data.cameras.new("CAM")
cd.lens = 35
cam = bpy.data.objects.new("CAM", cd)
cam.location, cam.rotation_euler = (0, -5, 1), (1.5707963, 0, 0)
sc.collection.objects.link(cam)
sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = map(int, res.split("x"))
bpy.ops.wm.save_as_mainfile(filepath=out)
"""

DUMP = """
import bpy, json, sys
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
sc, out = bpy.context.scene, {}
for f in (1, 25):
    sc.frame_set(f)
    p = world_to_camera_view(sc, sc.camera, Vector((0.35, 0.2, 1.3)))
    out[f] = {
        "cam": [list(r) for r in sc.camera.matrix_world],
        "sub": [list(r) for r in bpy.data.objects["SUBJECT_body"].matrix_world],
        "point": [p.x, p.y],
        "frames": [sc.frame_start, sc.frame_end],
        "rate": [sc.render.fps, sc.render.fps_base],
    }
json.dump(out, open(sys.argv[-1], "w"))
"""


def run(cmd):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-2000:]
    return p.stdout


def blender(*args):
    return run([blenderbin.find(), "-b", *args])


def make_scene(tmp, bg=0.02, x=0.0, res="640x360"):
    script, scene = tmp / "make.py", tmp / "mi escena.blend"
    script.write_text(SCENE)
    blender("--factory-startup", "--python-exit-code", "1", "-P", script, "--", scene, bg, x, res)
    return scene


def bake(tmp, scene, name, frames=48):
    out = tmp / f"{name}.blend"
    run([sys.executable, SCRIPTS / "move.py", f"--scene={scene}", "--move", name, "--frames", frames,
         "--out", out])  # fmt: skip
    script, dump = tmp / "dump.py", tmp / f"{name}.json"
    script.write_text(DUMP)
    blender(out, "--python-exit-code", "1", "-P", script, "--", dump)
    return out, json.loads(dump.read_text())


def make_guide(tmp, blend, aspect, long_edge=480):
    out = tmp / f"pack_{blend.stem}"
    blender(blend, "--python-exit-code", "1", "-P", SCRIPTS / "still.py", "--", "--out", out, "--shot", "S",
            "--aspect", aspect, "--long-edge", long_edge, "--engine", "eevee", "--samples", "4",
            "--track", "all")  # fmt: skip
    blender(blend, "--python-exit-code", "1", "-P", SCRIPTS / "guide.py", "--", "--out", out,
            "--aspect", aspect, "--long-edge", long_edge, "--depth", "--mask")  # fmt: skip
    for png in out.glob("*.png"):  # Blender stamps the .blend path, user name included
        assert b"tEXtFile" not in png.read_bytes(), png.name
    still = json.loads((out / "still.json").read_text())
    n = still["frame_range"][1] - still["frame_range"][0] + 1
    manifest.write_json(
        str(out / manifest.NAME), manifest.build(str(out), "S", {}, still["fps"], n)
    )
    return out


def red_column(pack, index):
    """Horizontal centre of the red pillar in a guide frame, as a fraction; None if not visible."""
    cmd = ["ffmpeg", "-v", "error", "-i", str(pack / "guide.mp4"), "-vf", f"select=eq(n\\,{index}),scale=160:90",
           "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]  # fmt: skip
    px = subprocess.run(cmd, capture_output=True, check=True).stdout
    xs = [i // 3 % 160 for i in range(0, len(px), 3) if px[i] > 90 and px[i + 1] < px[i] // 2]
    return sum(xs) / len(xs) / 160 if len(xs) > 20 else None


def close(a, b, tol=1e-4):
    return all(
        abs(x - y) < tol for r, s in zip(a, b, strict=True) for x, y in zip(r, s, strict=True)
    )


def test_camera_turn_and_subject_turn_are_different_things(tmp_path):
    scene = make_scene(tmp_path)
    cam_blend, cam = bake(tmp_path, scene, "camera_turntable")
    assert not close(cam["1"]["cam"], cam["25"]["cam"]) and close(cam["1"]["sub"], cam["25"]["sub"])
    sub_blend, sub = bake(tmp_path, scene, "subject_turntable")
    assert close(sub["1"]["cam"], sub["25"]["cam"]) and not close(sub["1"]["sub"], sub["25"]["sub"])
    _, old = bake(tmp_path, scene, "turntable")  # the old order reproduces the old path
    assert close(old["25"]["cam"], cam["25"]["cam"]) and close(old["25"]["sub"], cam["25"]["sub"])

    a, b = make_guide(tmp_path, cam_blend, "16:9"), make_guide(tmp_path, sub_blend, "16:9")
    before, after = red_column(a, 0), red_column(a, 3)
    assert before is not None and (after is None or abs(after - before) > 0.05)
    still = [red_column(b, i) for i in (0, 12, 24, 36)]
    assert max(still) - min(still) < 0.01
    masks = videoio.grey(str(b / "mask.mp4"), 160, 90)
    # the turn pivots on the centre of the box, so half a turn mirrors the mass, not the box
    mass = []
    for i in (0, 24):
        xs = [k % 160 for k, v in enumerate(masks[i]) if v > 128]
        mass.append(sum(xs) / len(xs) / 160)
    assert 0.02 < mass[1] - mass[0] < 0.08, mass


@pytest.mark.parametrize("bg", [0.0, 0.9])
@pytest.mark.parametrize("aspect,res", [("16:9", "640x360"), ("4:5", "512x640")])
def test_guide_clips_agree_with_the_camera(tmp_path, bg, aspect, res):
    scene = make_scene(tmp_path, bg=bg, res=res)
    blend, data = bake(tmp_path, scene, "dolly_in", 24)
    pack = make_guide(tmp_path, blend, aspect)
    assert guide_check.run(str(pack)) == ([], [])
    cam = json.loads((pack / "camera.json").read_text())
    w, h = cam["resolution"]
    f = cam["frames"][0]
    x, y, _ = guide.project(f["w2c_opencv"], f, (0.35, 0.2, 1.3))
    want = data["1"]["point"]  # Blender's own projection, origin bottom left
    assert abs(x / w - want[0]) * w < 0.5 and abs(y / h - (1 - want[1])) * h < 0.5


def test_intended_crop_is_told_apart(tmp_path):
    blend, _ = bake(tmp_path, make_scene(tmp_path, x=2.3), "static", 8)
    pack = make_guide(tmp_path, blend, "16:9")
    track = manifest.read(str(pack))["approved"]["framing"]["track"]
    assert all(p["cropped"] for p in track)
    assert guide_check.run(str(pack))[0] == []
    data = json.loads((pack / manifest.NAME).read_text())
    for p in data["approved"]["framing"]["track"]:
        p["cropped"] = False
    (pack / manifest.NAME).write_text(json.dumps(data))
    assert any("cut by the frame" in e for e in guide_check.run(str(pack))[0])


def test_batch_options_reach_the_files_and_the_sequence_compares(tmp_path):
    shots = {
        "project": {"title": "t", "duration_s": 4, "aspect": "4:5", "fps": "24000/1001", "keep": "project keep"},
        "shots": [
            {"id": "S010", "duration_frames": 24, "lens": 40, "camera_move": "static", "engine": "BLENDER_EEVEE",
             "samples": 16, "description": "a cup", "model": "reference", "target": "clay", "keep": "the handle"},
            {"id": "S020", "duration_frames": 48, "lens": 85, "camera_move": "dolly_in", "engine": "BLENDER_EEVEE",
             "samples": 24, "description": "a cup", "model": "reference", "carry": "guide", "target": "plate",
             "subject_motion": "steam rises slowly"},
        ],
    }  # fmt: skip
    path, out = tmp_path / "lista uno.json", tmp_path / "packs"
    path.write_text(json.dumps(shots))
    log = run(
        [
            sys.executable,
            SCRIPTS / "forge.py",
            "--shots",
            path,
            "--out",
            out,
            "--purpose",
            "packshot",
        ]
    )
    a, b = (manifest.read(str(out / s)) for s in ("S010", "S020"))
    assert (a["declared"]["target"], b["declared"]["target"]) == ("clay", "plate")
    assert "the handle" in (out / "S010/prompt.txt").read_text()
    assert "project keep" in (out / "S020/prompt.txt").read_text()
    assert "steam rises" in (out / "S020/prompt.txt").read_text()
    assert (a["scene"]["lens_mm"], b["scene"]["lens_mm"]) == (40, 85)
    assert (a["scene"]["samples"], b["scene"]["samples"]) == (16, 24)
    assert json.loads((out / "S010/still.json").read_text())["target"] == "clay"
    for sid, n in (("S010", 24), ("S020", 48)):
        v = videoio.probe(str(out / sid / "guide.mp4"))
        assert (v["frames"], v["fps"]) == (n, "24000/1001")
        assert manifest.verify(str(out / sid), manifest.read(str(out / sid))) == []
    assert "cuts [24]" in log
    seq = out / "sequence.json"
    rep = compare.run(str(seq), str(join(out, tmp_path)), str(tmp_path / "r"))
    c = {x["id"]: x for x in rep["checks"]}
    assert c["frames"]["status"] == c["fps"]["status"] == c["aspect"]["status"] == "pass"
    assert c["framing"]["status"] == "pass", c["framing"]
    # the two framings look too alike for the cut to be seen: it must not be called a deviation
    assert c["cut_1"]["status"] != "deviates", c["cut_1"]
    moved = tmp_path / "moved.mp4"  # everything 82 of 1024 pixels to the right
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(tmp_path / "joined.mp4"), "-vf",
         "pad=1024+82:1280:82:0:color=0x3c3c3c,crop=1024:1280:0:0", "-crf", "16", str(moved)],
        check=True)  # fmt: skip
    rep = compare.run(str(seq), str(moved), str(tmp_path / "r2"))
    got = {x["id"]: x for x in rep["checks"]}["framing"]
    assert got["status"] == "deviates" and abs(got["observed"] - 8) < 1.5, got


def join(out, tmp):
    joined = tmp / "joined.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(out / "S010/guide.mp4"), "-i", str(out / "S020/guide.mp4"),
         "-filter_complex", "[0:v][1:v]concat=n=2:v=1", "-crf", "16", "-pix_fmt", "yuv420p", str(joined)],
        check=True)  # fmt: skip
    return joined


def test_rerun_with_another_profile_leaves_nothing_behind(tmp_path):
    out = tmp_path / "pack"
    base = [
        sys.executable,
        SCRIPTS / "forge.py",
        "--subject",
        "a cup",
        "--move",
        "dolly_in",
        "--frames",
        "24",
    ]
    base += ["--engine", "eevee", "--samples", "4", "--out", out]
    run([*base, "--model", "reference"])
    (out / "notas.txt").write_text("mine")
    run([*base, "--model", "kling"])
    names = {p.name for p in out.iterdir()}
    assert not names & {"guide.mp4", "depth.mp4", "mask.mp4", "camera.json", "guide.json"}
    assert {"end_0024.png", "kling.json", "notas.txt"} <= names
    assert manifest.verify(str(out), manifest.read(str(out))) == []
    good = (out / "prompt.txt").read_text()
    bad = tmp_path / "roto.glb"
    bad.write_text("not a model")
    p = subprocess.run(
        [str(c) for c in [*base, "--model", "generic", "--subject-file", bad]], capture_output=True
    )
    assert p.returncode != 0 and (out / "prompt.txt").read_text() == good
    assert manifest.verify(str(out), manifest.read(str(out))) == []
