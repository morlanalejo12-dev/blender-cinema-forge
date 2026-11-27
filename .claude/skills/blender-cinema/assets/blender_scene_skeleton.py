"""Baseline cinematic scene. INSIDE Blender: blender -b -P this.py -- --out scene.blend"""
from __future__ import annotations
import argparse, sys

import bpy


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def main():
    a = parse()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    sc.cycles.samples = 256
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.cycles.transmission_bounces = 8
    sc.cycles.sample_clamp_indirect = 10.0
    sc.cycles.blur_glossy = 0.5
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    sc.render.fps = 24
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.film_transparent = False

    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0

    sc.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    sc.render.image_settings.color_depth = "16"
    for p in ("use_pass_diffuse", "use_pass_glossy", "use_pass_transmission",
              "use_pass_emit", "use_pass_mist", "use_pass_cryptomatte_object"):
        setattr(sc.view_layers[0], p, True)

    for name in ("CHARS", "PROPS", "ENV", "FX", "LIGHTS", "CAMS"):
        col = bpy.data.collections.new(name)
        sc.collection.children.link(col)

    cam_data = bpy.data.cameras.new("CAM_hero")
    cam_data.lens = 35
    cam_data.sensor_width = 36
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 2.8
    cam = bpy.data.objects.new("CAM_hero", cam_data)
    bpy.data.collections["CAMS"].objects.link(cam)
    cam.location = (6.0, -6.0, 2.2)
    sc.camera = cam

    world = bpy.data.worlds.new("WLD")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    sc.world = world

    sc.frame_start, sc.frame_end = 1, 144
    bpy.ops.wm.save_as_mainfile(filepath=a.out)
    print("saved", a.out)


main()
