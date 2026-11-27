"""Baseline cinematic scene, tolerant to API drift across Blender 4.2-5.x.

INSIDE Blender: blender -b -P this.py -- --out scene.blend
"""

from __future__ import annotations

import argparse
import sys

import bpy

PASSES = (
    "use_pass_diffuse_direct",
    "use_pass_diffuse_indirect",
    "use_pass_diffuse_color",
    "use_pass_glossy_direct",
    "use_pass_glossy_indirect",
    "use_pass_glossy_color",
    "use_pass_transmission_direct",
    "use_pass_transmission_indirect",
    "use_pass_transmission_color",
    "use_pass_emit",
    "use_pass_mist",
    "use_pass_z",
    "use_pass_cryptomatte_object",
    "use_pass_denoising_albedo",
    "use_pass_denoising_normal",
)


def parse():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def put(owner, attr, value):
    """Set only if the attribute exists and accepts the value."""
    if not hasattr(owner, attr):
        print(f"[skip] {attr}: not in this Blender")
        return False
    try:
        setattr(owner, attr, value)
        return True
    except (AttributeError, TypeError, ValueError) as e:
        print(f"[skip] {attr}: {e}")
        return False


def set_format(settings, candidates):
    for fmt in candidates:
        if put(settings, "file_format", fmt):
            return fmt
    return None


def main():
    a = parse()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    vl = sc.view_layers[0]

    put(sc.render, "engine", "CYCLES")
    if hasattr(sc, "cycles"):
        put(sc.cycles, "device", "GPU")
        put(sc.cycles, "samples", 256)
        put(sc.cycles, "use_denoising", True)
        put(sc.cycles, "max_bounces", 8)
        put(sc.cycles, "transmission_bounces", 8)
        put(sc.cycles, "sample_clamp_indirect", 10.0)
        put(sc.cycles, "blur_glossy", 0.5)

    put(sc.render, "resolution_x", 3840)
    put(sc.render, "resolution_y", 2160)
    put(sc.render, "resolution_percentage", 100)
    put(sc.render, "fps", 24)
    put(sc.render, "use_motion_blur", True)
    put(sc.render, "motion_blur_shutter", 0.5)

    put(sc.view_settings, "view_transform", "AgX")
    put(sc.view_settings, "look", "None")
    put(sc.view_settings, "exposure", 0.0)

    if hasattr(sc.render.image_settings, "media_type"):  # Blender 5.x
        put(sc.render.image_settings, "media_type", "MULTI_LAYER_IMAGE")
    fmt = set_format(sc.render.image_settings, ("OPEN_EXR_MULTILAYER", "OPEN_EXR"))
    if fmt and fmt.startswith("OPEN_EXR"):
        put(sc.render.image_settings, "color_depth", "16")
        put(sc.render.image_settings, "color_mode", "RGB")

    for p in PASSES:
        put(vl, p, True)

    for name in ("CHARS", "PROPS", "ENV", "FX", "LIGHTS", "CAMS"):
        col = bpy.data.collections.new(name)
        sc.collection.children.link(col)

    cam_data = bpy.data.cameras.new("CAM_hero")
    put(cam_data, "lens", 35)
    put(cam_data, "sensor_width", 36)
    if hasattr(cam_data, "dof"):
        put(cam_data.dof, "use_dof", True)
        put(cam_data.dof, "aperture_fstop", 2.8)
    cam = bpy.data.objects.new("CAM_hero", cam_data)
    bpy.data.collections["CAMS"].objects.link(cam)
    cam.location = (6.0, -6.0, 2.2)
    sc.camera = cam

    world = bpy.data.worlds.new("WLD")
    world.use_nodes = True
    if "Background" in world.node_tree.nodes:
        world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    sc.world = world

    sc.frame_start, sc.frame_end = 1, 144
    bpy.ops.wm.save_as_mainfile(filepath=a.out)
    print("saved", a.out, "format", fmt)


main()
