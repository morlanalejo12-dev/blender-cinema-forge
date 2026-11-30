#!/usr/bin/env python3
"""Scaffold a production folder and validate the shotlist."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
DIRS = ["shots", "renders", "qc", "audio", "assets", "versions", "dist"]


def validate(shotlist: dict) -> list[str]:
    errs = []
    for key in ("project", "shots"):
        if key not in shotlist:
            errs.append(f"missing '{key}'")
    for s in shotlist.get("shots", []):
        for key in ("id", "duration_frames", "lens", "camera_move", "engine"):
            if key not in s:
                errs.append(f"shot {s.get('id', '?')}: missing '{key}'")
        if s.get("duration_frames", 0) > 240:
            errs.append(f"shot {s.get('id')}: over 10s, split it")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brief", required=True)
    ap.add_argument("--shots")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    brief = json.load(open(a.brief)) if os.path.exists(a.brief) else {}
    shots = json.load(open(a.shots)) if a.shots and os.path.exists(a.shots) else {"shots": []}
    errs = validate(shots) if shots.get("shots") else []
    if errs:
        print("\n".join(errs))
        sys.exit(1)

    os.makedirs(a.out, exist_ok=True)
    for d in DIRS:
        os.makedirs(os.path.join(a.out, d), exist_ok=True)
    json.dump(brief, open(os.path.join(a.out, "project.json"), "w"), indent=2)
    json.dump(shots, open(os.path.join(a.out, "shotlist.json"), "w"), indent=2)

    blend = os.path.join(a.out, "scene.blend")
    import blenderbin

    exe = blenderbin.find()
    if exe:
        rc = subprocess.run(
            [
                exe,
                "-b",
                "--factory-startup",
                "-P",
                os.path.join(SKILL, "assets", "blender_scene_skeleton.py"),
                "--",
                "--out",
                blend,
            ]
        ).returncode
        if rc != 0 or not os.path.exists(blend):
            sys.exit(f"scene skeleton failed (exit {rc}); no {blend}")
    else:
        print("[warn] blender not on PATH; scene.blend not created")
    print(f"project ready at {a.out}")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
