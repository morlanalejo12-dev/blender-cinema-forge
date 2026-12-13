#!/usr/bin/env python3
"""Camera options compared before the full render: two (or more) orbits of the same shot.

forge.py --options runs this; forge.py --choose packs from the option you pick. Inside Blender:

blender -b scene.blend -P options.py -- prepare --seconds 10 --front auto --face --out base.blend --info base.json
blender -b A.blend     -P options.py -- preview --id A --out options/A [--long-edge 640] [--label]
blender -b base.blend  -P options.py -- orient --out options/orientation
blender -b moved.blend -P options.py -- path --json path.json

prepare  finds the subject's front (a material named label/etiqueta/logo/front on SUBJECT*, a
         FRONT empty in the imported file, or --front +X|-X|+Y|-Y|<degrees>), turns the start
         camera round the subject to face it (--face), and writes the slow-orbit limit.
preview  renders start, middle and end with a caption burned in, measures the label (the share
         of its printed mark that faces the camera and is not hidden, against frame 1, plus an ID
         render of its pixels and the angle off the front) and fingerprints the camera path.
orient   four views of the subject with the side that faces the camera, to point at the front.
path     the camera path fingerprint of a .blend, to check a pack against the option chosen.
The label numbers say how much of the label faces the camera. They do not say it is readable:
that is judged on the sheet.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import framing  # noqa: E402

try:
    import bpy
    from mathutils import Matrix, Vector
except ImportError:
    bpy = None

FOLDER = "options"
OPTIONS = "options.json"
CHOICE = "choice.json"
SCHEMA = "bcf.options/1"
IDS = "ABCD"
LABEL_NAME = re.compile(r"label|etiqueta|logo|front|frente", re.IGNORECASE)
AXES = {"+X": 90.0, "-X": -90.0, "+Y": 180.0, "-Y": 0.0}  # azimuth of the camera facing that side
LABEL_MIN = 0.75  # the label keeps 3/4 of its frame-1 facing area at every sampled frame
MAX_VIEW_DEG = 60.0  # a surface turned further than this from the camera does not count as facing
MARK_NAME = re.compile(r"ink|logo|text|print|mark|letter|tinta|texto", re.IGNORECASE)
SHADED = {"MESH", "CURVE", "SURFACE", "META", "FONT"}
SAMPLES = 9  # ID frames per option, start and end included
SHORT, WIDE = 0.4, 0.9  # default arcs as fractions of the slow-orbit limit
MAX_FRONT_ANGLE = 60.0  # without label pixels: the front stays within this of the camera
ROLES = ("start", "middle", "end")
STILL_SUBJECT = "none, it stays still on its base while the camera circles it; it does not spin"


# ---------------------------------------------------------------- pure helpers


def azimuth(v):
    """Degrees of a horizontal direction, 0 = -Y (where build_scene puts the camera), +90 = +X."""
    return math.degrees(math.atan2(v[0], -v[1]))


def from_azimuth(deg):
    r = math.radians(deg)
    return (math.sin(r), -math.cos(r))


def parse_front(text):
    """auto, none, an axis (+X -X +Y -Y, Blender axes after import, Z up) or degrees."""
    t = str(text).strip().upper()
    if t in ("AUTO", "NONE"):
        return t.lower()
    if t in AXES:
        return AXES[t]
    try:
        return float(t)
    except ValueError:
        raise SystemExit(
            f"--front {text!r}: use auto, none, +X, -X, +Y, -Y or an azimuth in degrees"
        ) from None


def side_name(deg):
    """The axis that faces the camera at this azimuth, or the angle when it is between axes."""
    for name, az in AXES.items():
        if abs((deg - az + 180) % 360 - 180) < 1:
            return name
    return f"{deg:.0f} deg"


def orbit_limit(seconds, sensor_w, lens):
    """Largest eased orbit (deg) under the judder rule of move.py: HFOV/7 deg/s at its peak."""
    return framing.max_pan_deg_s(sensor_w, lens) * seconds / 1.5


def default_arcs(limit):
    """A short and a wide orbit, both under the slow-orbit limit, at least 2 deg apart."""
    wide = math.floor(WIDE * limit)
    short = max(1, round(SHORT * limit))
    if wide - short < 2:
        raise SystemExit(
            f"the slow-orbit limit is {limit:.1f} deg: too small for two different orbits. "
            "Use more --seconds or a wider --lens (fewer mm), or pass --arcs with --allow-fast"
        )
    return [short, wide]


def parse_arcs(text, limit=None, allow_fast=False):
    try:
        arcs = [float(x) for x in str(text).split(",") if x.strip()]
    except ValueError:
        raise SystemExit(f"--arcs {text!r}: degrees separated by commas, e.g. 20,45") from None
    if not 2 <= len(arcs) <= len(IDS):
        raise SystemExit(f"--arcs needs 2 to {len(IDS)} values, got {len(arcs)}")
    if any(a <= 0 or a > 180 for a in arcs) or len(set(arcs)) != len(arcs):
        raise SystemExit("--arcs: different positive angles up to 180; --direction sets the side")
    if limit is not None and not allow_fast:
        over = [a for a in arcs if a > limit]
        if over:
            raise SystemExit(
                f"--arcs {', '.join(f'{a:g}' for a in over)} deg is over the slow-orbit limit of "
                f"{limit:.1f} deg for this lens and length: lower it, add --seconds, or --allow-fast"
            )
    return [int(a) if a == int(a) else a for a in arcs]


def signed(arc, direction):
    return arc if direction == "ccw" else -arc


def describe(arc_signed):
    """Plain words for a signed orbit: + is counter-clockwise seen from above."""
    side = "counter-clockwise" if arc_signed > 0 else "clockwise"
    travel = "right" if arc_signed > 0 else "left"
    return f"orbit {abs(arc_signed):g}° {side} seen from above (the camera travels to its {travel})"


def short_caption(option_id, arc_signed):
    side = "counter-clockwise" if arc_signed > 0 else "clockwise"
    travel = "right" if arc_signed > 0 else "left"
    return f"{option_id} · orbit {abs(arc_signed):g}° {side} (camera moves {travel})"


def path_sha(rows):
    """Fingerprint of a camera path: per frame, the camera-to-world matrix and the lens."""
    h = hashlib.sha256()
    for r in rows:
        h.update(json.dumps(r, separators=(",", ":")).encode())
    return h.hexdigest()


def label_verdict(samples, minimum=LABEL_MIN):
    """samples: [{frame, ratio, angle_deg}] or None. Returns the check, worded honestly."""
    if not samples:
        return {
            "status": "not measured",
            "why": "no label material, FRONT marker or --front: the label is not known",
        }
    worst = min(samples, key=lambda s: s["ratio"])
    end = samples[-1]
    ok = worst["ratio"] >= minimum
    return {
        "status": "kept" if ok else "turns away",
        "checked": worst.get("checked", "label"),
        "minimum": minimum,
        "worst_frame": worst["frame"],
        "worst_ratio": round(worst["ratio"], 3),
        "end_ratio": round(end["ratio"], 3),
        "end_angle_deg": round(end["angle_deg"], 1),
        "what": (
            f"share of the {worst.get('checked', 'label')} facing the camera within "
            f"{MAX_VIEW_DEG:g} deg and not hidden, against frame 1; legibility is judged by eye"
        ),
    }


def front_verdict(angles, max_deg=MAX_FRONT_ANGLE):
    """A front given as a direction only (FRONT marker, --front): geometry, no pixels."""
    worst = max(angles, key=lambda s: s["angle_deg"])
    return {
        "status": "kept" if worst["angle_deg"] <= max_deg else "turns away",
        "max_angle_deg": max_deg,
        "worst_frame": worst["frame"],
        "worst_angle_deg": worst["angle_deg"],
        "end_angle_deg": angles[-1]["angle_deg"],
        "what": "angle between the front and the camera; there are no label pixels to count",
    }


def check(option, minimum=LABEL_MIN):
    """The label check of one previewed option: facing share when there is a label, else angle."""
    if option.get("label_samples"):
        return label_verdict(option["label_samples"], minimum)
    if option.get("front_angles"):
        return front_verdict(option["front_angles"])
    return label_verdict(None)


def check_shared(opts, tol=1e-4):
    """The options may differ only in the arc: same start camera, lens and length."""
    first = opts[0]
    for o in opts[1:]:
        start = all(
            abs(x - y) <= tol
            for r1, r2 in zip(first["start_c2w"], o["start_c2w"], strict=True)
            for x, y in zip(r1, r2, strict=True)
        )
        if (
            not start
            or o["lens_mm"] != first["lens_mm"]
            or o["frame_count"] != first["frame_count"]
        ):
            raise SystemExit(
                f"options {first['id']} and {o['id']} do not share the start, lens and length: "
                "they would not compare the arc alone"
            )
    return {
        "start_c2w": first["start_c2w"],
        "lens_mm": first["lens_mm"],
        "frame_count": first["frame_count"],
        "scene": "one prepared scene (base.blend): light and subject identical, only the arc differs",
    }


def publish(stage, dest):
    """Swap a finished preview folder in; the earlier one goes to .bcf-options-previous."""
    prev = os.path.join(os.path.dirname(dest), ".bcf-options-previous")
    if os.path.exists(dest):
        shutil.rmtree(prev, ignore_errors=True)
        os.replace(dest, prev)
    os.replace(stage, dest)


def sample_frames(first, last, n=SAMPLES):
    mid = (first + last) // 2
    step = (last - first) / max(1, n - 1)
    return sorted({first, mid, last, *(round(first + i * step) for i in range(n))})


def sheet(rows, out, cell_w=640):
    """rows: [[png, png, png], ...] -> one JPG, one option per row, start | middle | end."""
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg is not on PATH: the comparison sheet is built with it")
    cols = len(rows[0])
    ins = [x for row in rows for p in row for x in ("-i", p)]
    n = len(rows) * cols
    fc = "".join(f"[{i}]scale={cell_w}:-2,setsar=1[c{i}];" for i in range(n))
    lay = "|".join(
        f"{'+'.join(f'w{j}' for j in range(c)) or '0'}_{'+'.join(f'h{k * cols}' for k in range(r)) or '0'}"
        for r in range(len(rows))
        for c in range(cols)
    )
    fc += "".join(f"[c{i}]" for i in range(n)) + f"xstack=inputs={n}:layout={lay}:fill=black"
    part = out + ".part.jpg"
    cmd = ["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", fc]
    subprocess.run([*cmd, "-frames:v", "1", "-q:v", "3", part], check=True)
    os.replace(part, out)
    return out


def load(folder):
    """options.json of an --options run, with the folder it came from."""
    path = os.path.join(folder, FOLDER, OPTIONS)
    if not os.path.exists(path):
        raise SystemExit(
            f"{path} not found: run forge.py --options first (same --out), then --choose"
        )
    data = json.load(open(path, encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise SystemExit(f"{path}: schema {data.get('schema')!r} is not {SCHEMA}")
    return data


def pick(data, option_id):
    ids = [o["id"] for o in data["options"]]
    if option_id not in ids:
        raise SystemExit(f"option {option_id!r} is not in this preview; choose one of {ids}")
    return next(o for o in data["options"] if o["id"] == option_id)


def save_choice(folder, data, option_id):
    import manifest

    opt = pick(data, option_id)
    choice = {
        "options_run": data["run_id"],
        "option": option_id,
        "arc_deg": opt["arc_deg"],
        "camera_path_sha256": opt["camera_path_sha256"],
    }
    manifest.write_json(os.path.join(folder, FOLDER, CHOICE), choice)
    return choice


def saved_choice(folder, data):
    path = os.path.join(folder, FOLDER, CHOICE)
    if not os.path.exists(path):
        raise SystemExit("no saved choice: pass --choose with the option letter shown on the sheet")
    choice = json.load(open(path, encoding="utf-8"))
    if choice.get("options_run") != data["run_id"]:
        raise SystemExit(
            "the saved choice belongs to an earlier preview; pass --choose with a letter"
        )
    return choice["option"]


# ---------------------------------------------------------------- inside Blender


def subject_meshes(prefix):
    return [o for o in bpy.data.objects if o.name.startswith(prefix) and o.type == "MESH"]


def center_of(obs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
    return Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)])


def is_label(mat):
    return mat is not None and bool(LABEL_NAME.search(mat.name))


def find_front(prefix, front):
    """(azimuth deg or None, source). Order: --front, label material, FRONT marker."""
    if front not in ("auto", "none"):
        return float(front), "--front"
    if front == "none":
        return None, "none"
    obs = subject_meshes(prefix)
    total = Vector((0.0, 0.0, 0.0))  # sum of world normals x area (Newell): the label's facing
    names = set()
    for o in obs:
        labels = {i for i, s in enumerate(o.material_slots) if is_label(s.material)}
        if not labels:
            continue
        names |= {o.material_slots[i].material.name for i in labels}
        mw, vs = o.matrix_world, o.data.vertices
        for p in o.data.polygons:
            if p.material_index not in labels:
                continue
            pts = [mw @ vs[i].co for i in p.vertices]
            for j, cur in enumerate(pts):
                nxt = pts[(j + 1) % len(pts)]
                total += Vector(
                    (
                        (cur.y - nxt.y) * (cur.z + nxt.z),
                        (cur.z - nxt.z) * (cur.x + nxt.x),
                        (cur.x - nxt.x) * (cur.y + nxt.y),
                    )
                )
    if names and math.hypot(total.x, total.y) > 1e-9:
        return azimuth((total.x, total.y)), "label material " + ", ".join(sorted(names))
    for o in obs:
        if "bcf_front" in o:
            return float(o["bcf_front"]), "FRONT marker in the model file"
    return None, "not found"


def turn_camera(cam, center, deg):
    """Rotate the camera round the subject's vertical axis; framing and height stay the same."""
    rot = Matrix.Translation(center) @ Matrix.Rotation(math.radians(deg), 4, "Z")
    cam.matrix_world = rot @ Matrix.Translation(-center) @ cam.matrix_world


def cam_azimuth(cam, center):
    d = cam.matrix_world.translation - center
    return azimuth((d.x, d.y))


def camera_rows(sc, cam):
    rows = []
    for f in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f)
        rows.append(
            {
                "frame": f,
                "c2w": [[round(x, 5) for x in r] for r in cam.matrix_world],
                "lens": round(cam.data.lens, 4),
            }
        )
    return rows


def resolution(long_edge):
    r = bpy.context.scene.render
    aspect = r.resolution_x / r.resolution_y
    w, h = (long_edge, long_edge / aspect) if aspect >= 1 else (long_edge * aspect, long_edge)
    return int(round(w / 2) * 2), int(round(h / 2) * 2)


def set_engine(sc, engine, samples):
    if engine == "eevee":
        for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            try:
                sc.render.engine = e
                break
            except TypeError:
                continue
        sc.eevee.taa_render_samples = samples
    else:
        sc.render.engine = "CYCLES"
        sc.cycles.samples = samples
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.use_denoising = True
    vs = sc.view_settings
    vs.view_transform, vs.exposure = "AgX", 0.0
    sc.render.use_compositing = sc.render.use_sequencer = False


def caption(sc, text, size):
    r = sc.render
    for p in dir(r):
        if p.startswith("use_stamp_"):
            try:
                setattr(r, p, False)
            except (AttributeError, TypeError):
                pass
    r.use_stamp = bool(text)
    r.use_stamp_note = bool(text)
    r.stamp_note_text = text
    r.stamp_font_size = size


def png(sc, rgb=True):
    s = sc.render.image_settings
    if hasattr(s, "media_type"):
        s.media_type = "IMAGE"
    s.file_format = "PNG"
    s.color_mode, s.color_depth = ("RGB" if rgb else "BW"), "8"


def render(sc, frame, path):
    sc.frame_set(frame)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def label_faces(obs):
    """[(object, polygon indices)] to check: the printed mark when the label names one (a label
    material whose name says ink, logo, text, print or mark), else every label material."""
    picked = []
    for o in obs:
        idx = {i for i, s in enumerate(o.material_slots) if is_label(s.material)}
        mark = {i for i in idx if MARK_NAME.search(o.material_slots[i].material.name)}
        picked.append((o, idx, mark))
    use_mark = any(mark for _, _, mark in picked)
    faces = [(o, mark if use_mark else idx) for o, idx, mark in picked if idx]
    return [(o, i) for o, i in faces if i], use_mark


def facing(sc, faces, every_label):
    """Share of the checked label area that faces the camera within MAX_VIEW_DEG and that no
    other surface hides (ray cast from each face to the camera; label surfaces do not hide)."""
    dg = bpy.context.evaluated_depsgraph_get()
    cam = sc.camera.matrix_world.translation
    cos_max = math.cos(math.radians(MAX_VIEW_DEG))
    seen = total = 0.0
    for o, idx in faces:
        mw = o.matrix_world
        nm = mw.to_3x3().inverted_safe().transposed()
        scale = abs(mw.to_3x3().determinant()) ** (2 / 3)
        for p in o.data.polygons:
            if p.material_index not in idx:
                continue
            area = p.area * scale
            total += area
            c, n = mw @ p.center, (nm @ p.normal).normalized()
            to_cam = cam - c
            dist = to_cam.length
            d = to_cam / dist
            if n.dot(d) >= cos_max and not hidden(sc, dg, c + n * 1e-4, d, dist, every_label):
                seen += area
    return seen / total if total else 0.0


def hidden(sc, dg, origin, d, dist, every_label, hops=4):
    for _ in range(hops):
        hit, loc, _n, index, ob, _m = sc.ray_cast(dg, origin, d, distance=dist)
        if not hit:
            return False
        src = ob.original if hasattr(ob, "original") else ob
        if index not in every_label.get(src.name, ()):
            return True
        step = (loc - origin).length + 1e-4  # a label surface: look past it
        origin, dist = origin + d * step, dist - step
        if dist <= 0:
            return False
    return False


def label_pass(sc, prefix, frames, folder, long_edge=320):
    """Per sampled frame: the facing share of the label (geometry, the check) and its pixels in
    an ID render (label white, everything else black and opaque), saved as label_####.png."""
    import numpy as np

    obs = subject_meshes(prefix)
    faces, use_mark = label_faces(obs)
    if not faces:
        return None
    every_label = {
        o.name: {p.index for p in o.data.polygons if p.material_index in idx}
        for o, idx in (
            (o, {i for i, s in enumerate(o.material_slots) if is_label(s.material)}) for o in obs
        )
    }
    out = []
    for f in frames:
        sc.frame_set(f)
        out.append({"frame": f, "facing": round(facing(sc, faces, every_label), 4)})
    shaded = [o for o in sc.objects if o.type in SHADED]
    saved = {o.name: [s.material for s in o.material_slots] for o in shaded}
    labels = {o.name: [is_label(s.material) for s in o.material_slots] for o in obs}
    c = sc.cycles
    settings = (
        sc.world, sc.render.engine, sc.view_settings.view_transform, c.samples,
        c.use_denoising, c.max_bounces, c.use_adaptive_sampling,
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage,
    )  # fmt: skip

    def flat(name, value):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs[0].default_value = (value, value, value, 1)
        nt.links.new(em.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
        return m

    white, black = flat("BCF_LABEL_ID", 1.0), flat("BCF_OTHER_ID", 0.0)
    for o in shaded:
        if not o.material_slots:
            o.data.materials.append(black)
        flags = labels.get(o.name, [])
        for i, s in enumerate(o.material_slots):
            s.material = white if i < len(flags) and flags[i] else black
    world = bpy.data.worlds.new("BCF_ID_BLACK")
    sc.world, world.use_nodes = world, True
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs[1].default_value = 0
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = 1, False, 0
    sc.cycles.use_adaptive_sampling = False
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = resolution(long_edge)
    sc.render.resolution_percentage = 100
    caption(sc, "", 12)
    png(sc, rgb=False)
    for s in out:
        path = render(sc, s["frame"], os.path.join(folder, f"label_{s['frame']:04d}.png"))
        img = bpy.data.images.load(path)
        px = np.empty(len(img.pixels), dtype=np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        s["pixels"] = int((px[0::4] > 0.5).sum())
    for key, base in (("ratio", out[0]["facing"]), ("pixel_ratio", out[0]["pixels"])):
        for s in out:
            s[key] = round(s["facing" if key == "ratio" else "pixels"] / base, 4) if base else 0.0
    for s in out:
        s["checked"] = "printed mark" if use_mark else "label"
    for o in shaded:  # back to the real look for the beauty frames
        for s, m in zip(o.material_slots, saved[o.name], strict=False):
            s.material = m
        if not saved[o.name]:
            o.data.materials.clear()
    (
        sc.world, sc.render.engine, sc.view_settings.view_transform, c.samples,
        c.use_denoising, c.max_bounces, c.use_adaptive_sampling,
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage,
    ) = settings  # fmt: skip
    return out


def cmd_prepare(a):
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        sys.exit("the scene has no active camera")
    obs = subject_meshes(a.subject)
    if not obs:
        sys.exit(f"no mesh named {a.subject}*: name the subject or pass --subject PREFIX")
    center = center_of(obs)
    mw = cam.matrix_world.copy()  # a constraint would undo the turn: keep where it puts the camera
    cam.constraints.clear()
    cam.parent = None
    cam.matrix_world = mw
    front, source = find_front(a.subject, parse_front(a.front))
    turned = 0.0
    if front is not None and a.face:
        turned = (front - cam_azimuth(cam, center) + 180) % 360 - 180
        turn_camera(cam, center, turned)
        bpy.context.view_layer.update()
    r = sc.render
    sensor = framing.horizontal_sensor(cam.data.sensor_width, r.resolution_x, r.resolution_y)
    info = {
        "front": None if front is None else {"azimuth_deg": round(front, 2), "source": source},
        "front_search": source,
        "camera_turned_deg": round(turned, 2),
        "start_azimuth_deg": round(cam_azimuth(cam, center), 2),
        "lens_mm": round(cam.data.lens, 3),
        "sensor_mm": round(sensor, 3),
        "slow_orbit_limit_deg": round(orbit_limit(a.seconds, sensor, cam.data.lens), 2),
    }
    sc["bcf_front"] = json.dumps(info["front"])
    tmp = a.out + ".part.blend"
    bpy.ops.wm.save_as_mainfile(filepath=tmp)
    os.replace(tmp, a.out)
    json.dump(info, open(a.info, "w", encoding="utf-8"), indent=2)
    where = f"{source}, azimuth {front:.0f} deg" if front is not None else source
    print(f"[options] front: {where}; camera turned {turned:.1f} deg")
    print(f"[options] slow-orbit limit {info['slow_orbit_limit_deg']} deg at {cam.data.lens:g} mm")


def cmd_preview(a):
    sc = bpy.context.scene
    cam = sc.camera
    os.makedirs(a.out, exist_ok=True)
    move = json.loads(sc.get("bcf_move", "{}"))
    front = json.loads(sc.get("bcf_front", "null"))
    first, last = sc.frame_start, sc.frame_end
    roles = {"start": first, "middle": (first + last) // 2, "end": last}
    rows = camera_rows(sc, cam)
    label = angles = None
    if front is not None:
        frames = sample_frames(first, last)
        center = center_of(subject_meshes(a.subject))
        angles = []
        for f in frames:
            sc.frame_set(f)
            off = abs((cam_azimuth(cam, center) - front["azimuth_deg"] + 180) % 360 - 180)
            angles.append({"frame": f, "angle_deg": round(off, 2)})
        if a.label:
            label = label_pass(sc, a.subject, frames, a.out)
            for s, g in zip(label or [], angles, strict=False):
                s["angle_deg"] = g["angle_deg"]
    w, h = resolution(a.long_edge)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    set_engine(sc, a.engine, a.samples)
    png(sc)
    arc = move.get("arc_deg") or 0.0
    by_frame = {s["frame"]: s for s in label or []}
    by_angle = {s["frame"]: s for s in angles or []}
    cells = {}
    for role, f in roles.items():
        text = f"{short_caption(a.id, arc)}\n{role}, frame {f}"
        if f in by_frame:
            s = by_frame[f]
            text += f" · label facing {s['ratio']:.0%} · {s['angle_deg']:.0f}° off the front"
        elif f in by_angle:
            text += f" · front {by_angle[f]['angle_deg']:.0f}° off the camera"
        caption(sc, text, max(12, h // 24))
        cells[role] = os.path.basename(render(sc, f, os.path.join(a.out, f"{role}.png")))
    data = {
        "id": a.id,
        "arc_deg": arc,
        "description": describe(arc) if arc else "no orbit",
        "frames": roles,
        "frame_count": last - first + 1,
        "cells": cells,
        "label_samples": label,
        "front_angles": angles,
        "start_c2w": rows[0]["c2w"],
        "lens_mm": rows[0]["lens"],
        "camera_path_sha256": path_sha(rows),
        "engine": sc.render.engine,
        "resolution": [w, h],
    }
    json.dump(data, open(os.path.join(a.out, "option.json"), "w", encoding="utf-8"), indent=2)
    print(f"[options] {a.id}: {data['description']}, {len(cells)} frames -> {a.out}")


def cmd_orient(a):
    sc = bpy.context.scene
    cam = sc.camera
    os.makedirs(a.out, exist_ok=True)
    center = center_of(subject_meshes(a.subject))
    w, h = resolution(a.long_edge)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    set_engine(sc, a.engine, a.samples)
    png(sc)
    sc.frame_set(sc.frame_start)
    for o in list(cam.constraints):
        cam.constraints.remove(o)
    cam.animation_data_clear()
    paths = []
    for i in range(4):
        side = side_name(round(cam_azimuth(cam, center)))
        caption(sc, f"view {i + 1}: the {side} side faces the camera · --front {side}", h // 20)
        paths.append(render(sc, sc.frame_start, os.path.join(a.out, f"side_{i + 1}.png")))
        turn_camera(cam, center, 90)
        bpy.context.view_layer.update()
    print(f"[options] orientation: four sides -> {a.out}")


def cmd_path(a):
    sc = bpy.context.scene
    rows = camera_rows(sc, sc.camera)
    data = {"frames": len(rows), "camera_path_sha256": path_sha(rows), "start_c2w": rows[0]["c2w"]}
    json.dump(data, open(a.json, "w", encoding="utf-8"), indent=2)
    print(f"[options] camera path {data['camera_path_sha256'][:12]} ({len(rows)} frames)")


def parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--out", required=True)
    p.add_argument("--info", required=True)
    p.add_argument("--seconds", type=float, required=True)
    p.add_argument("--front", default="auto")
    p.add_argument("--face", action="store_true", help="turn the start camera to the front")
    for name in ("preview", "orient"):
        p = sub.add_parser(name)
        p.add_argument("--out", required=True)
        p.add_argument("--long-edge", type=int, default=640)
        p.add_argument("--engine", choices=["cycles", "eevee"], default="cycles")
        p.add_argument("--samples", type=int, default=16)
    sub.choices["preview"].add_argument("--id", required=True)
    sub.choices["preview"].add_argument("--label", action="store_true")
    p = sub.add_parser("path")
    p.add_argument("--json", required=True)
    for p in sub.choices.values():
        p.add_argument("--subject", default="SUBJECT")
    return ap


def inside_blender():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    a = parser().parse_args(argv)
    for k in ("out", "info", "json"):
        if getattr(a, k, None):
            setattr(a, k, os.path.abspath(getattr(a, k)))
    {"prepare": cmd_prepare, "preview": cmd_preview, "orient": cmd_orient, "path": cmd_path}[a.cmd](
        a
    )


if __name__ == "__main__":
    import clierr

    if bpy is None:
        sys.exit("options.py runs inside Blender (blender -b scene.blend -P options.py -- ...)")
    clierr.run(inside_blender, __file__)
