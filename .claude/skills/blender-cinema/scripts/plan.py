#!/usr/bin/env python3
"""Render budget calculator and shotlist linter. Exit 1 on violations."""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timing  # noqa: E402


def lint(shotlist: dict) -> list[str]:
    errs: list[str] = []
    shots = shotlist.get("shots", [])
    fps = shotlist.get("project", {}).get("fps", 24)
    static = {"static", "locked"}

    for s in shots:
        try:
            n = timing.whole(s.get("duration_frames"), f"{s.get('id')}: duration_frames")
            if timing.seconds(n, fps) > timing.EDIT_SHOT_MAX_S:
                errs.append(f"{s.get('id')}: over {timing.EDIT_SHOT_MAX_S}s")
        except SystemExit as e:
            errs.append(str(e))

    for a, b in zip(shots, shots[1:], strict=False):
        if a.get("lens") == b.get("lens") and a.get("camera_move") == b.get("camera_move"):
            errs.append(f"{a.get('id')}->{b.get('id')}: same lens and move")
        if a.get("camera_move") in static and b.get("camera_move") in static:
            errs.append(f"{a.get('id')}->{b.get('id')}: two static shots in a row")

    if shots and not any(s.get("camera_move") not in static for s in shots):
        errs.append("no moving shot in the piece")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shotlist")
    ap.add_argument("--gpu-minutes", type=float)
    ap.add_argument("--json")
    a = ap.parse_args()

    data = json.load(open(a.shotlist))
    project = data.get("project", {})
    fps = project.get("fps", 24)
    shots = data.get("shots", [])
    total = sum(
        timing.whole(s.get("duration_frames"), f"{s.get('id')}: duration_frames") for s in shots
    )
    est = sum(s.get("estimated_gpu_minutes", 0) for s in shots)
    budget = a.gpu_minutes or project.get("budget_gpu_minutes") or 0
    errs = lint(data)

    print(f"shots {len(shots)}  duration {timing.seconds(total, fps):.2f}s  est {est:.0f} GPU-min")
    if budget:
        print(f"budget {budget:.0f} GPU-min ({est / budget * 100:.0f}% used)")
        if est > budget:
            errs.append(f"over budget {est:.0f} > {budget:.0f}")

    if timing.seconds(total, fps) > timing.SEQUENCE_MAX_S:
        errs.append(f"the piece is over {timing.SEQUENCE_MAX_S}s")
    for e in errs:
        print(f"[lint] {e}")
    if a.json:
        json.dump({"errors": errs, "frames": total, "estimate": est}, open(a.json, "w"), indent=2)
    print(f"\n{len(errs)} issue(s)")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
