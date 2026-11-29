#!/usr/bin/env python3
"""Scene validator. Runs INSIDE Blender.

blender -b scene.blend -P validate_scene.py -- --json qc/scene.json --budget-m 500000
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

import bmesh
import bpy

FINDINGS: list[dict] = []
POLY_BUDGET = 2_000_000
FPS_OK = (23, 24, 25, 30, 48, 50, 60)


def add(sev: str, code: str, msg: str, obj: str | None = None):
    FINDINGS.append({"severity": sev, "code": code, "message": msg, "object": obj})


def parse():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--budget-m", type=int, default=POLY_BUDGET)
    ap.add_argument("--final", action="store_true")
    return ap.parse_args(argv)


def check_scene(scene, args):
    r = scene.render
    if not scene.camera:
        add("BLOCKER", "no_camera", "Scene has no active camera")
    if scene.frame_end <= scene.frame_start:
        add("BLOCKER", "frame_range", f"Invalid range {scene.frame_start}-{scene.frame_end}")
    if args.final and r.resolution_percentage != 100:
        add("BLOCKER", "resolution_pct", f"resolution_percentage = {r.resolution_percentage}")
    if r.fps not in FPS_OK:
        add("WARN", "fps", f"Unusual fps {r.fps}")

    if r.engine == "CYCLES":
        cy = scene.cycles
        if args.final and cy.samples < 64:
            add("BLOCKER", "samples", f"cycles.samples={cy.samples} for a final render")
        if args.final and not cy.use_denoising:
            add("WARN", "denoise", "Denoising disabled on a final render")
        if cy.device != "GPU":
            add("WARN", "cpu_render", "Cycles on CPU; final render will be slow")
        if cy.max_bounces > 16:
            add("WARN", "bounces", f"max_bounces={cy.max_bounces} is expensive")
    elif r.engine.startswith("BLENDER_EEVEE"):  # BLENDER_EEVEE_NEXT in 4.2-4.5
        if args.final and scene.eevee.taa_render_samples < 64:
            add("WARN", "eevee_samples", "Low EEVEE samples for a final")

    vt = scene.view_settings.view_transform
    if vt not in ("AgX", "Filmic", "Standard", "Khronos PBR Neutral"):
        add("WARN", "color_mgmt", f"view_transform={vt}")
    if vt == "Filmic":
        add("WARN", "filmic", "Filmic on new work; use AgX")
    if r.use_motion_blur and not 0.2 <= r.motion_blur_shutter <= 1.0:
        add("WARN", "shutter", f"motion_blur_shutter={r.motion_blur_shutter}")


def check_data(budget):
    total = 0
    seen = {}
    for img in bpy.data.images:
        if img.source == "FILE" and not img.packed_file:
            if not os.path.exists(bpy.path.abspath(img.filepath)):
                add("BLOCKER", "missing_texture", img.filepath, img.name)
    for lib in bpy.data.libraries:
        if not os.path.exists(bpy.path.abspath(lib.filepath)):
            add("BLOCKER", "missing_lib", lib.filepath)
    for ob in bpy.context.view_layer.objects:
        base = ob.name.split(".")[0]
        if base in seen:
            add("WARN", "dup_name", f"Duplicate base name with {seen[base]}", ob.name)
        seen.setdefault(base, ob.name)
        if ob.type != "MESH":
            continue
        total += len(ob.data.polygons)
        if any(not math.isfinite(v) for row in ob.matrix_world for v in row):
            add("BLOCKER", "nan_transform", "Non-finite transform", ob.name)
        if ob.hide_render:
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        # Open borders (a ground plane) are fine; wire edges and >2-face edges are not.
        bad = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary)
        bm.free()
        if bad:
            add("WARN", "non_manifold", f"{bad} non-manifold edges", ob.name)
        if not ob.data.uv_layers and any(m and m.use_nodes for m in ob.data.materials):
            add("WARN", "no_uv", "Textured material without UVs", ob.name)
    if total > budget:
        add("BLOCKER", "poly_budget", f"{total} polys over budget {budget}")
    else:
        add("OK", "poly_budget", f"{total} polys")


def main():
    args = parse()
    check_scene(bpy.context.scene, args)
    check_data(args.budget_m)
    blockers = [f for f in FINDINGS if f["severity"] == "BLOCKER"]
    report = {"blend": bpy.data.filepath, "blockers": len(blockers), "findings": FINDINGS}
    for f in FINDINGS:
        print(f"[{f['severity']:7}] {f['code']}: {f['message']} {f.get('object') or ''}")
    if args.json:
        os.makedirs(os.path.dirname(args.json) or ".", exist_ok=True)
        with open(args.json, "w") as fh:
            json.dump(report, fh, indent=2)
    print(f"\n{len(blockers)} blocker(s)")
    sys.exit(1 if blockers else 0)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clierr  # noqa: E402

clierr.run(main, __file__)
