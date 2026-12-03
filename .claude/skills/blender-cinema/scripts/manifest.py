#!/usr/bin/env python3
"""shot.json: the versioned description of an approved shot, or of a sequence of shots.

python3 manifest.py packs/S010            print what the pack can say (old packs included)
python3 manifest.py packs/S010 --verify   check every fingerprint; exit 1 on a difference

Three kinds of data, kept apart: "declared" is what the operator asked for, "scene" is what
Blender reported, and measurements of a final video never go in here: compare.py writes them
to its own report. Paths are relative to the manifest, with "/". Frames are zero-based and
the interval is half-open: [0, 48) is frames 0 to 47. Blender frame = index + blender_first.
"sha256" is a fingerprint of the local file, not proof of where it came from.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timing  # noqa: E402

NAME = "shot.json"
SCHEMA = "bcf.shot/1"
CONVENTION = "zero-based, half-open [first, end)"
FRAMING_TOL = 3.0  # percent of frame width
CUT_TOL = 1  # frames


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def fingerprint(folder, skip=()):
    out = []
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if os.path.isfile(path) and name not in (NAME, *skip):
            out.append({"path": name, "bytes": os.path.getsize(path), "sha256": sha256(path)})
    return out


def tool_versions(blender=None):
    v = {"python": platform.python_version(), "blender": blender}
    try:
        p = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=20)
        v["ffmpeg"] = p.stdout.split()[2] if p.returncode == 0 else None
    except (OSError, IndexError, subprocess.TimeoutExpired):
        v["ffmpeg"] = None
    return v


def write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def _load(folder, name):
    path = os.path.join(folder, name)
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


def build(folder, shot_id, declared, fps, n_frames):
    """Manifest of a finished pack folder."""
    still, pack = _load(folder, "still.json") or {}, _load(folder, "pack.json") or {}
    guide = _load(folder, "guide.json")
    track = still.get("subject_track") or []
    rate = timing.parse_fps(fps)
    return {
        "schema": SCHEMA,
        "shot_id": shot_id,
        "run_id": uuid.uuid4().hex,
        "timing": {
            "fps": timing.fps_str(rate),
            "frame_count": n_frames,
            "interval": [0, n_frames],
            "convention": CONVENTION,
            "blender_first": (still.get("frame_range") or [1])[0],
        },
        "declared": declared | {"carried_by": pack.get("carried_by")},
        "scene": {
            "camera": still.get("camera"),
            "lens_mm": still.get("lens_mm"),
            "aspect": still.get("aspect"),
            "resolution": still.get("resolution"),
            "guide_resolution": guide and guide["resolution"],
            "frame_range": still.get("frame_range"),
            "fps": still.get("fps"),
            "engine": still.get("engine"),
            "samples": still.get("samples"),
            "denoise": still.get("denoise"),
            "move": still.get("move"),
        },
        "approved": {
            "cuts": [],
            "cut_tolerance_frames": CUT_TOL,
            "framing": {
                "point": "centre of the subject's bounding box, projected",
                "unit": "x and y as fractions of the frame; displacement in percent of the width",
                "tolerance_pct_width": FRAMING_TOL,
                "camera_static": declared.get("camera_static"),
                "track": track,
            },
        },
        "references": [f for f in ("guide.mp4", "depth.mp4", "mask.mp4", "camera.json",
                                   *(still.get("files") or {}).values())
                       if os.path.exists(os.path.join(folder, f))],
        "versions": tool_versions(still.get("blender")),
        "files": fingerprint(folder),
    }  # fmt: skip


def sequence(root, sub):
    """Manifest of several shots played back to back: cuts and the tracks, re-timed."""
    shots = [read(os.path.join(root, s)) for s in sub]
    rates = {s["timing"]["fps"] for s in shots}
    if len(rates) > 1:
        raise SystemExit(f"shots have different fps: {', '.join(sorted(rates))}")
    cuts, track, at = [], [], 0
    for s in shots:
        if at:
            cuts.append(at)
        for p in s["approved"]["framing"]["track"]:
            track.append(p | {"frame": p["frame"] + at})
        at += s["timing"]["frame_count"]
    first = shots[0]
    return {
        "schema": SCHEMA,
        "shot_id": "+".join(s["shot_id"] for s in shots),
        "run_id": uuid.uuid4().hex,
        "timing": first["timing"]
        | {"frame_count": at, "interval": [0, at], "blender_first": None},
        "declared": {"shots": [s["shot_id"] for s in shots]},
        "scene": {"aspect": first["scene"]["aspect"], "resolution": first["scene"]["resolution"]},
        "approved": {
            "cuts": cuts,
            "cut_tolerance_frames": CUT_TOL,
            "framing": first["approved"]["framing"] | {"track": track, "camera_static": None},
        },
        "references": [f"{s}/{r}" for s, m in zip(sub, shots, strict=True) for r in m["references"]],
        "versions": first["versions"],
        "files": [
            {"path": f"{s}/{NAME}", "bytes": os.path.getsize(os.path.join(root, s, NAME)),
             "sha256": sha256(os.path.join(root, s, NAME))}
            for s in sub
        ],
    }  # fmt: skip


def legacy(folder):
    """What a pack made before shot.json can contribute, and what it cannot."""
    still, guide = _load(folder, "still.json"), _load(folder, "guide.json")
    if not still:
        raise SystemExit(f"{folder} has no {NAME} and no still.json: it is not a Forge pack")
    move = still.get("move") or {}
    rng = (guide or {}).get("frames") or move.get("frames")
    fps = (guide or {}).get("fps") or move.get("fps")
    cannot = ["fingerprints", "subject track (framing cannot be compared)", "run id"]
    if not (rng and fps):
        cannot.append("frame count and fps (duration cannot be compared)")
    n = rng[1] - rng[0] + 1 if rng else None
    return {
        "schema": SCHEMA,
        "legacy": True,
        "cannot_provide": cannot,
        "shot_id": still.get("shot"),
        "run_id": None,
        "timing": {
            "fps": timing.fps_str(timing.parse_fps(fps)) if fps else None,
            "frame_count": n,
            "interval": [0, n] if n else None,
            "convention": CONVENTION,
            "blender_first": rng[0] if rng else None,
        },
        "declared": {"move": move.get("move")},
        "scene": {k: still.get(k) for k in ("camera", "lens_mm", "aspect", "resolution")},
        "approved": {
            "cuts": [],
            "cut_tolerance_frames": CUT_TOL,
            "framing": {"tolerance_pct_width": FRAMING_TOL, "track": []},
        },
        "references": list((guide or {}).get("files", {}).values()),
        "versions": {"blender": still.get("blender")},
        "files": [],
    }


def check(data):
    errs = []
    if not isinstance(data, dict):
        return ["the manifest must be a JSON object"]
    if data.get("schema") != SCHEMA:
        errs.append(f"schema {data.get('schema')!r} is not {SCHEMA}")
        return errs
    t, ap = data.get("timing"), data.get("approved")
    if not isinstance(t, dict) or not isinstance(ap, dict):
        return errs + ["timing and approved must be objects"]
    n = t.get("frame_count")
    if n is not None and (isinstance(n, bool) or not isinstance(n, int) or n < 1):
        errs.append("timing.frame_count must be a whole number >= 1")
        n = None
    if t.get("fps") is not None:
        try:
            timing.parse_fps(t["fps"])
        except SystemExit as e:
            errs.append(f"timing.{e}")
    if n and t.get("interval") != [0, n]:
        errs.append(f"timing.interval must be [0, {n}]")
    for c in ap.get("cuts", []):
        if isinstance(c, bool) or not isinstance(c, int) or (n and not 0 < c < n):
            errs.append(f"approved.cuts: {c!r} is not a frame inside the shot")
    for p in (ap.get("framing") or {}).get("track", []):
        ok = isinstance(p, dict) and all(
            isinstance(p.get(k), (int, float)) and not isinstance(p.get(k), bool)
            for k in ("frame", "x", "y")
        )
        if not ok:
            errs.append(f"approved.framing.track: bad point {p!r}")
    for e in data.get("files", []):
        path = e.get("path", "") if isinstance(e, dict) else ""
        if (
            not path
            or os.path.isabs(path)
            or ".." in path.split("/")
            or ":" in path
            or "\\" in path
        ):
            errs.append(f"files: {path!r} is not a relative path inside the pack")
    return errs


def read(path):
    """Manifest from a pack folder or a .json file. Packs older than shot.json are read too."""
    if os.path.isdir(path):
        inner = os.path.join(path, NAME)
        if not os.path.exists(inner):
            return legacy(path)
        path = inner
    data = json.load(open(path, encoding="utf-8"))
    errs = check(data)
    if errs:
        raise SystemExit(f"{path}: " + "; ".join(errs))
    return data


def verify(folder, data):
    bad = []
    for e in data["files"]:
        path = os.path.join(folder, e["path"])
        if not os.path.exists(path):
            bad.append(f"{e['path']}: missing")
        elif sha256(path) != e["sha256"]:
            bad.append(f"{e['path']}: changed since the manifest was written")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pack", help="pack folder or manifest .json")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    data = read(a.pack)
    if data.get("legacy"):
        print("older pack, read from still.json. It cannot provide:")
        for c in data["cannot_provide"]:
            print(f"  - {c}")
    if a.verify:
        root = a.pack if os.path.isdir(a.pack) else os.path.dirname(os.path.abspath(a.pack))
        bad = verify(root, data)
        print("\n".join(bad) or f"{len(data['files'])} file(s) match their fingerprint")
        return 1 if bad else 0
    print(json.dumps({k: v for k, v in data.items() if k not in ("files", "approved")}, indent=2))


if __name__ == "__main__":
    import clierr

    sys.exit(clierr.run(main, __file__))
