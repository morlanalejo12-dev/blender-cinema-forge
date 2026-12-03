"""Shared helpers for the template scenes. Procedural only: no external assets, CC0 by design.

Each templates/<name>/scene.py does:  blender -b --factory-startup -P scene.py -- --out scene.blend
Options every scene accepts: --res 1920x1080 --samples 128 --frames 96
"""

from __future__ import annotations

import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
)
import timing  # noqa: E402


def args(extra=None):
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--frames", type=int, default=96)
    ap.add_argument("--fps", default="24")
    for flag, kw in (extra or {}).items():
        ap.add_argument(flag, **kw)
    return ap.parse_args(argv)


def setup(a):
    """Empty scene with cinema defaults: Cycles, AgX, 24 fps, 180 deg shutter, OIDN."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "GPU"  # falls back to CPU when no GPU is configured
    cy.samples = a.samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = True
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces = 8, 3, 4
    cy.transmission_bounces, cy.transparent_max_bounces, cy.volume_bounces = 8, 8, 0
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.sample_clamp_indirect, cy.blur_glossy = 10.0, 0.5
    w, h = (int(v) for v in a.res.lower().split("x"))
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.fps, sc.render.fps_base = timing.blender_rate(a.fps)
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "AgX"
    sc.frame_start, sc.frame_end = 1, a.frames
    return sc


def material(
    name,
    color=(0.8, 0.8, 0.8),
    rough=0.5,
    metal=0.0,
    transmission=0.0,
    ior=1.45,
    emission=None,
    strength=0.0,
    coat=0.0,
):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    vals = {
        "Base Color": (*color, 1.0),
        "Roughness": rough,
        "Metallic": metal,
        "Transmission Weight": transmission,
        "IOR": ior,
        "Coat Weight": coat,
    }
    if emission:
        vals |= {"Emission Color": (*emission, 1.0), "Emission Strength": strength}
    for k, v in vals.items():
        if k in b.inputs:
            b.inputs[k].default_value = v
    return m


def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def link(m, a, b):
    m.node_tree.links.new(a, b)


def node(m, kind, **props):
    n = m.node_tree.nodes.new(kind)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def assign(ob, *mats):
    for m in mats:
        ob.data.materials.append(m)
    return ob


def mod(ob, kind, **props):
    md = ob.modifiers.new(kind.lower(), kind)
    for k, v in props.items():
        setattr(md, k, v)
    return md


def smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def active():
    return bpy.context.view_layer.objects.active


def area(name, loc, target, power, size=(1.0, 1.0), kelvin=6500):
    lt = bpy.data.lights.new(name, "AREA")
    lt.shape = "RECTANGLE"
    lt.size, lt.size_y = size
    lt.energy = power
    if hasattr(lt, "use_temperature"):
        lt.use_temperature, lt.temperature = True, kelvin
    ob = bpy.data.objects.new(name, lt)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    aim(ob, target)
    return ob


def sun(name, elevation_deg, azimuth_deg, strength, kelvin=5500, angle_deg=1.0):
    lt = bpy.data.lights.new(name, "SUN")
    lt.energy, lt.angle = strength, math.radians(angle_deg)
    if hasattr(lt, "use_temperature"):
        lt.use_temperature, lt.temperature = True, kelvin
    ob = bpy.data.objects.new(name, lt)
    bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (math.radians(90 - elevation_deg), 0, math.radians(azimuth_deg))
    return ob


def aim(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens=50, fstop=None, focus=None):
    cd = bpy.data.cameras.new("CAM_hero")
    cd.lens, cd.sensor_width = lens, 36
    cd.clip_end = 2000
    cam = bpy.data.objects.new("CAM_hero", cd)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = loc
    aim(cam, target)
    if fstop:
        cd.dof.use_dof, cd.dof.aperture_fstop = True, fstop
        cd.dof.focus_distance = focus or (Vector(target) - Vector(loc)).length
    bpy.context.scene.camera = cam
    return cam


def world_color(color, strength=1.0):
    w = bpy.data.worlds.new("WLD")
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*color, 1.0)
    bg.inputs["Strength"].default_value = strength
    bpy.context.scene.world = w
    return w


def fog(name, loc, size, density, color=(1, 1, 1), anisotropy=0.3, falloff=True):
    """Volume box. falloff=True fades density to 0 at the top (camera inside or near the
    box: no hard lid) but is ray-marched; in very large boxes the automatic step shows as
    arcs, so use falloff=False (homogeneous, sampled analytically) when the camera is above."""
    bpy.ops.mesh.primitive_cube_add(location=loc)
    ob = active()
    ob.name = name
    ob.scale = size
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(bsdf(m))
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Anisotropy"].default_value = anisotropy
    vol.inputs["Density"].default_value = density
    if falloff:
        coord = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        fade = nt.nodes.new("ShaderNodeMapRange")
        fade.inputs["From Min"].default_value, fade.inputs["From Max"].default_value = -1.0, 1.0
        fade.inputs["To Min"].default_value, fade.inputs["To Max"].default_value = density, 0.0
        nt.links.new(coord.outputs["Object"], sep.inputs[0])
        nt.links.new(sep.outputs["Z"], fade.inputs["Value"])
        nt.links.new(fade.outputs["Result"], vol.inputs["Density"])
    vol.inputs["Color"].default_value = (*color, 1.0)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    ob.data.materials.append(m)
    ob.visible_shadow = False
    return ob


def save(a):
    bpy.ops.wm.save_as_mainfile(filepath=a.out)
    print("saved", a.out)
