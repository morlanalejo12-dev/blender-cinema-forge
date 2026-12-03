#!/usr/bin/env python3
"""Looks as data: light rig, world and atmosphere, applied to any scene. presets/lookdev/*.json

python3 lookdev.py --list
python3 lookdev.py --suggest --north "night docks in the rain" [--reference ref/reference.json] [-n 4]
python3 lookdev.py --scene in.blend --look sodium_night --out looks/sodium_night.blend

A look is lighting, not a filter: the plate stays neutral (still.py), so the video model gets
the light baked into the image, never a grade it would amplify. The rig is placed relative to
the camera and sized to the subject (objects named SUBJECT*), so one look works on any scene:
  azimuth_deg  0 = from the camera, 90 = from frame right, -90 = frame left, 180 = from behind
  elevation_deg above the subject's horizon; softness = light size / subject size
  intensity    1.0 = the archetypes' own key; AREA watts scale with distance squared
  kelvin or color [r, g, b]; fog density = optical depth from the camera to the subject
Lights named KEY / FILL / RIM / SUN* / LOOK_* are replaced; other lights are practicals and
take the look's practicals (kelvin, intensity_x). Outside Blender it relaunches itself.
--suggest picks varied looks on purpose: the best match first, then the most different ones,
so the choice is between real alternatives, not four versions of the same idea.
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
LOOKS = os.path.join(SKILL, "presets", "lookdev")
sys.path.insert(0, HERE)

try:
    import bpy
    from mathutils import Vector
except ImportError:
    bpy = None

ROLES = ("key", "fill", "rim")
WATTS_PER_M2 = 22.0  # AREA watts = intensity * this * distance^2 (the archetypes' key = 1.0)
SUN_STRENGTH = 4.0
REPLACED = re.compile(r"^(KEY|FILL|RIM|SUN|LOOK_)", re.I)
# words people write -> look tags (English and Spanish)
SYNONYMS = {
    "night": ["night", "noche", "nocturno", "nocturna", "dark", "oscuro", "oscura"],
    "warm": [
        "warm",
        "calido",
        "cálido",
        "calida",
        "cálida",
        "golden",
        "dorado",
        "orange",
        "naranja",
    ],
    "cool": ["cool", "cold", "frio", "frío", "fria", "fría", "blue", "azul"],
    "fog": ["fog", "haze", "mist", "niebla", "bruma", "neblina", "humo", "smoke"],
    "rain": ["rain", "lluvia", "wet", "mojado", "charcos"],
    "sunset": ["sunset", "atardecer", "dusk", "ocaso"],
    "neon": ["neon", "neón", "cyberpunk", "club", "synth"],
    "clean": ["clean", "limpio", "limpia", "minimal", "minimalista", "white", "blanco"],
    "dramatic": [
        "dramatic",
        "dramático",
        "dramatico",
        "drama",
        "intense",
        "intenso",
        "epic",
        "épico",
    ],
    "soft": ["soft", "suave", "overcast", "nublado"],
    "urban": [
        "urban",
        "urbano",
        "city",
        "ciudad",
        "street",
        "calle",
        "docks",
        "puerto",
        "industrial",
    ],
    "luxury": ["luxury", "lujo", "premium", "elegant", "elegante"],
    "nostalgic": ["nostalgic", "nostalgia", "nostálgico", "memory", "recuerdo"],
    "ethereal": ["ethereal", "dream", "sueño", "etéreo", "mágico", "magic"],
    "documentary": ["documentary", "documental", "natural", "real", "honest"],
    "silhouette": ["silhouette", "silueta", "backlit", "contraluz"],
}


# ---------------------------------------------------------------- data (plain python)


def names() -> list[str]:
    return sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(f"{LOOKS}/*.json"))


def load(name: str) -> dict:
    path = name if name.endswith(".json") else os.path.join(LOOKS, f"{name}.json")
    if not os.path.exists(path):
        raise FileNotFoundError(f"look {name!r} not found; looks: {', '.join(names())}")
    with open(path, encoding="utf-8") as f:
        look = json.load(f)
    errs = validate(look)
    if errs:
        raise ValueError(f"look {name}: " + "; ".join(errs))
    return look


def validate(look: dict) -> list[str]:
    errs = []
    for k in ("name", "tags", "lights", "world"):
        if k not in look:
            errs.append(f"missing {k}")
    for role in ROLES:
        lt = look.get("lights", {}).get(role)
        if lt is None:
            errs.append(f"lights.{role} missing")
            continue
        if lt.get("type", "AREA") not in ("AREA", "SUN"):
            errs.append(f"lights.{role}.type must be AREA or SUN")
        if ("kelvin" in lt) == ("color" in lt):
            errs.append(f"lights.{role}: give kelvin or color, not both")
        if not 0 <= lt.get("intensity", -1) <= 10:
            errs.append(f"lights.{role}.intensity must be 0..10")
        if not -90 <= lt.get("elevation_deg", 0) <= 90:
            errs.append(f"lights.{role}.elevation_deg must be -90..90")
    fog = look.get("fog")
    if fog and not 0 < fog.get("density", 0) <= 1:
        errs.append("fog.density must be in (0, 1]")
    return errs


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-záéíóúñ]+", (text or "").lower()))


def tags_from_text(text: str) -> set[str]:
    w = words(text)
    return {tag for tag, syn in SYNONYMS.items() if w & set(syn)} | w


def tags_from_reference(ref: dict | None) -> set[str]:
    if not ref:
        return set()
    out = set()
    v, c = ref.get("value", {}), ref.get("colour", {})
    if v.get("mean", 0.5) < 0.22:
        out |= {"night", "dark"}
    if v.get("mean", 0.5) > 0.55:
        out |= {"bright", "clean"}
    if v.get("contrast", 0.5) > 0.7:
        out.add("contrast")
    if c.get("warmth", 0) > 0.06:
        out |= {"warm", "golden"}
    if c.get("warmth", 0) < -0.04:
        out |= {"cool", "blue"}
    if c.get("saturation_p90", 0) > 0.6:
        out |= {"saturated", "neon"}
    if c.get("saturation", 1) < 0.12:
        out |= {"soft", "documentary"}
    return out


def similarity(a: dict, b: dict) -> float:
    ta, tb = set(a["tags"]), set(b["tags"])
    return len(ta & tb) / max(1, len(ta | tb))


def suggest(north: str = "", reference: dict | None = None, n: int = 4) -> list[dict]:
    """Best match first, then the looks most different from those already chosen."""
    want = tags_from_text(north) | tags_from_reference(reference)
    looks = [load(x) for x in names()]
    for lk in looks:
        hits = set(lk["tags"]) & want
        lk["_score"] = len(hits)
        lk["_why"] = ("matches " + ", ".join(sorted(hits))) if hits else "contrast option"
    looks.sort(key=lambda lk: (-lk["_score"], lk["name"]))
    chosen = [looks[0]]
    while len(chosen) < min(n, len(looks)):
        rest = [lk for lk in looks if lk not in chosen]
        # keep relevance but punish sameness: a real alternative beats a near-duplicate
        best = max(
            rest,
            key=lambda lk: (
                lk["_score"] * 0.5 - max(similarity(lk, c) for c in chosen) * 3,
                -names().index(lk["name"]),
            ),
        )
        chosen.append(best)
    if want and n >= 3 and all(c["_score"] > 0 for c in chosen):  # always one wild card
        rest = [lk for lk in looks if lk not in chosen]
        if rest:
            wild = min(rest, key=lambda lk: max(similarity(lk, c) for c in chosen))
            wild["_why"] = "wild card: the opposite of the brief, to test it"
            chosen[-1] = wild
    return [
        {"name": c["name"], "why": c["_why"], "use_when": c.get("use_when", "")} for c in chosen
    ]


def kelvin_rgb(k: float) -> tuple[float, float, float]:
    """Approximate blackbody colour (Tanner Helland), for Blenders without use_temperature."""
    t = k / 100
    r = 255 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = (
        99.4708025861 * math.log(t) - 161.1195681661
        if t <= 66
        else 288.1221695283 * (t - 60) ** -0.0755148492
    )
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    return tuple(max(0.0, min(255.0, c)) / 255 for c in (r, g, b))


def placement(center, size, cam, azimuth_deg, elevation_deg, dist_k=3.0):
    """Light position (plain tuples) for an azimuth relative to the camera, around the subject."""
    fx, fy = cam[0] - center[0], cam[1] - center[1]
    norm = math.hypot(fx, fy) or 1.0
    fx, fy = fx / norm, fy / norm  # from subject toward the camera, horizontal
    rx, ry = -fy, fx  # frame right, seen from the camera: (forward x up) with forward = -f
    a, e = math.radians(azimuth_deg), math.radians(elevation_deg)
    hx, hy = math.cos(a) * fx + math.sin(a) * rx, math.cos(a) * fy + math.sin(a) * ry
    d = max(dist_k * size, 1.5)
    return (
        center[0] + math.cos(e) * hx * d,
        center[1] + math.cos(e) * hy * d,
        center[2] + math.sin(e) * d,
    ), d


# ---------------------------------------------------------------- inside Blender


def subject_frame():
    bpy.context.view_layer.update()
    sc = bpy.context.scene
    subs = [o for o in sc.objects if o.name.startswith("SUBJECT")]
    if not sc.camera:
        sys.exit("the scene has no camera: set one (scene.camera) before applying a look")
    if subs:
        pts = [o.matrix_world @ Vector(c) for o in subs for c in o.bound_box]
        lo = Vector([min(p[i] for p in pts) for i in range(3)])
        hi = Vector([max(p[i] for p in pts) for i in range(3)])
        return (lo + hi) / 2, max((hi - lo).length, 0.2)
    cam = sc.camera  # no subject: the point the camera looks at, at its focus distance
    d = cam.data.dof.focus_distance or 5.0
    fwd = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    return cam.matrix_world.translation + fwd * d, d / 3


def set_colour(ld, spec):
    if "color" in spec:
        if hasattr(ld, "use_temperature"):
            ld.use_temperature = False
        ld.color = spec["color"]
    elif hasattr(ld, "use_temperature"):
        ld.use_temperature, ld.temperature = True, spec["kelvin"]
    else:
        ld.color = kelvin_rgb(spec["kelvin"])


def apply_world(look):
    sc = bpy.context.scene
    spec = look["world"]
    w = sc.world or bpy.data.worlds.new("WLD")
    sc.world = w
    w.use_nodes = True
    bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        bg = w.node_tree.nodes.new("ShaderNodeBackground")
        out = next(n for n in w.node_tree.nodes if n.type == "OUTPUT_WORLD")
        w.node_tree.links.new(bg.outputs[0], out.inputs["Surface"])
    if not bg.inputs["Color"].is_linked:  # a procedural sky keeps its colours, takes the strength
        bg.inputs["Color"].default_value = (*spec["color"], 1.0)
    bg.inputs["Strength"].default_value = spec["strength"]


def apply_fog(look, center, size):
    import scene_kit

    for o in [o for o in bpy.data.objects if o.name.startswith("LOOK_FOG")]:
        bpy.data.objects.remove(o, do_unlink=True)
    fog = look.get("fog")
    if not fog:
        return None
    cam = bpy.context.scene.camera.matrix_world.translation
    span = (cam - center).length
    mid = (cam + center) / 2
    half = span / 2 + size * 2
    density = fog["density"] / max(span, 1.0)  # same optical depth at any scale
    ob = scene_kit.fog(
        "LOOK_FOG",
        tuple(mid),
        (half * 1.4, half * 1.4, half * 1.4),
        density,
        tuple(fog.get("color", (1, 1, 1))),
        fog.get("anisotropy", 0.3),
        falloff=False,
    )
    ob.hide_select = True
    return density


def apply(look):
    sc = bpy.context.scene
    center, size = subject_frame()
    cam = sc.camera.matrix_world.translation
    for o in [o for o in sc.objects if o.type == "LIGHT" and REPLACED.match(o.name)]:
        bpy.data.objects.remove(o, do_unlink=True)
    made = []
    for role in ROLES:
        spec = look["lights"][role]
        kind = spec.get("type", "AREA")
        pos, d = placement(
            tuple(center), size, tuple(cam), spec["azimuth_deg"], spec["elevation_deg"]
        )
        ld = bpy.data.lights.new(f"LOOK_{role.upper()}", kind)
        set_colour(ld, spec)
        if kind == "AREA":
            ld.shape = "DISK"
            ld.size = max(0.05, spec.get("softness", 1.0) * size)
            ld.energy = spec["intensity"] * WATTS_PER_M2 * d * d
        else:
            ld.energy = spec["intensity"] * SUN_STRENGTH
            ld.angle = math.radians(max(0.5, spec.get("softness", 0.5) * 10))
        ob = bpy.data.objects.new(f"LOOK_{role.upper()}", ld)
        sc.collection.objects.link(ob)
        ob.location = pos
        ob.rotation_euler = (center - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        made.append(f"{role} {ld.energy:.0f}{'W' if kind == 'AREA' else ''} @ {d:.1f} m")
    prac = look.get("practicals", {})
    others = [o for o in sc.objects if o.type == "LIGHT" and not o.name.startswith("LOOK_")]
    for o in others:
        o.data.energy *= prac.get("intensity_x", 1.0)
        if "kelvin" in prac or "color" in prac:
            set_colour(o.data, prac)
    apply_world(look)
    density = apply_fog(look, center, size)
    sc["bcf_look"] = look["name"]
    print(f"[look] {look['name']}: " + ", ".join(made))
    if others:
        print(f"[look] {len(others)} practical light(s) kept")
    if density:
        print(f"[look] fog density {density:.4f}")


def inside_blender():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--look", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    sys.path.insert(0, os.path.join(SKILL, "templates"))
    apply(load(a.look))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), copy=True)
    print(f"saved {a.out}")


# ---------------------------------------------------------------- launcher


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--suggest", action="store_true")
    ap.add_argument("--north", default="")
    ap.add_argument("--reference", help="reference.json from reference.py")
    ap.add_argument("-n", type=int, default=4)
    ap.add_argument("--scene")
    ap.add_argument("--look")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.list:
        for n in names():
            lk = load(n)
            print(f"{n:<15} {lk.get('use_when', '')}")
        return
    if a.suggest:
        ref = json.load(open(a.reference, encoding="utf-8")) if a.reference else None
        for s in suggest(a.north, ref, a.n):
            print(f"{s['name']:<15} {s['why']}")
        return
    if not (a.scene and a.look and a.out):
        sys.exit("pass --list, --suggest, or --scene, --look and --out")
    load(a.look)  # fail fast, before Blender starts
    import blenderbin

    cmd = [
        blenderbin.require(),
        "-b",
        os.path.abspath(a.scene),
        "--python-exit-code",
        "1",
        "-P",
        os.path.abspath(__file__),
        "--",
        "--look",
        a.look,
        "--out",
        os.path.abspath(a.out),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    for ln in (p.stdout + p.stderr).splitlines():
        if ln.startswith(("[look]", "saved", "Error", "Traceback")) or p.returncode:
            print(ln)
    if p.returncode or not os.path.exists(a.out):
        sys.exit(f"look {a.look} failed on {a.scene}")


if __name__ == "__main__":
    import clierr

    clierr.run(inside_blender if bpy is not None else main, __file__)
