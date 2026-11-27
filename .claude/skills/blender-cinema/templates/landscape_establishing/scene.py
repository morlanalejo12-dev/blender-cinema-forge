"""Landscape establishing: a 1920s lighthouse on a cliff at sunset over the sea (--fog optional).

blender -b --factory-startup -P scene.py -- --out scene.blend [--res 1920x1080 --samples 128]
Procedural terrain, physical sky, no external assets.
"""

import math
import os
import sys

import bpy
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scene_kit as k  # noqa: E402

a = k.args(
    {
        "--sun-bearing": {"type": float, "default": 112.0, "help": "deg clockwise from +Y"},
        "--fog": {"type": float, "default": 0.0, "help": "low fog density, e.g. 0.003"},
    }
)
sc = k.setup(a)
PLATEAU = 14.0


def coast(x):
    return 8.0 + 6.0 * noise.noise(Vector((x * 0.03, 0.0, 0.5)))


def smoothstep(e0, e1, v):
    t = min(max((v - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def height(x, y):
    cl = coast(x)
    land = smoothstep(cl - 2.5, cl + 0.8, y)
    roll = 3.5 * noise.noise(Vector((x * 0.025, y * 0.025, 1.0))) + 6 * smoothstep(40, 70, y)
    rock = 3.0 * noise.fractal(Vector((x * 0.15, y * 0.15, 2.0)), 0.8, 2.2, 5)
    return -3.0 + (PLATEAU + 3.0 + roll) * land + rock * (1 - abs(2 * land - 1))


# Terrain
bpy.ops.mesh.primitive_grid_add(
    x_subdivisions=300, y_subdivisions=300, size=240, location=(0, 90, 0)
)
terrain = k.active()
terrain.name = "TERRAIN"
for v in terrain.data.vertices:
    v.co.z = height(v.co.x, v.co.y + 90)
k.smooth(terrain)

ground = k.material("ground", rough=0.88)
g = k.bsdf(ground)
geo = k.node(ground, "ShaderNodeNewGeometry")
sep = k.node(ground, "ShaderNodeSeparateXYZ")
ramp = k.node(ground, "ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.72, 0.86
ramp.color_ramp.elements[0].color = (0.16, 0.13, 0.11, 1)  # rock
ramp.color_ramp.elements[1].color = (0.13, 0.16, 0.05, 1)  # dry grass
tex = k.node(ground, "ShaderNodeTexNoise")
tex.inputs["Scale"].default_value = 6.0
bump = k.node(ground, "ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.35
k.link(ground, geo.outputs["Normal"], sep.inputs[0])
k.link(ground, sep.outputs["Z"], ramp.inputs["Fac"])
patches = k.node(ground, "ShaderNodeTexNoise")  # large tonal patches in the grass
patches.inputs["Scale"].default_value = 0.08
tone = k.node(ground, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
tone.inputs["Factor"].default_value = 0.6
k.link(ground, ramp.outputs["Color"], tone.inputs["A"])
k.link(ground, patches.outputs["Color"], tone.inputs["B"])
k.link(ground, tone.outputs["Result"], g.inputs["Base Color"])
k.link(ground, tex.outputs["Fac"], bump.inputs["Height"])
k.link(ground, bump.outputs["Normal"], g.inputs["Normal"])
terrain.data.materials.append(ground)

# Sea
bpy.ops.mesh.primitive_plane_add(size=800, location=(0, 0, 0))
sea_ob = k.active()
sea_ob.name = "SEA"
sea = k.material("sea", (0.004, 0.02, 0.03), rough=0.18, ior=1.33)  # blurs sky-LUT steps
# Ripples in metres (Object coords); Generated coords stretch them over the 800 m plane.
scoord = k.node(sea, "ShaderNodeTexCoord")
waves = k.node(sea, "ShaderNodeTexNoise")
waves.inputs["Scale"].default_value = 0.35
waves.inputs["Detail"].default_value = 6.0
sbump = k.node(sea, "ShaderNodeBump")
sbump.inputs["Strength"].default_value = 0.08
k.link(sea, scoord.outputs["Object"], waves.inputs["Vector"])
k.link(sea, waves.outputs["Fac"], sbump.inputs["Height"])
k.link(sea, sbump.outputs["Normal"], k.bsdf(sea).inputs["Normal"])
sea_ob.data.materials.append(sea)

# Lighthouse
base = Vector((0.0, coast(0.0) + 6.0, height(0.0, coast(0.0) + 6.0)))
paint = k.material("paint", rough=0.55)
coord = k.node(paint, "ShaderNodeTexCoord")
bands = k.node(paint, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z")
bands.inputs["Scale"].default_value = 0.42
bands.inputs["Distortion"].default_value = 0.0
pr = k.node(paint, "ShaderNodeValToRGB")
pr.color_ramp.interpolation = "CONSTANT"
pr.color_ramp.elements[0].color = (0.78, 0.77, 0.73, 1)
pr.color_ramp.elements[1].position = 0.5
pr.color_ramp.elements[1].color = (0.45, 0.04, 0.03, 1)
k.link(paint, coord.outputs["Object"], bands.inputs["Vector"])
k.link(paint, bands.outputs["Fac"], pr.inputs["Fac"])
k.link(paint, pr.outputs["Color"], k.bsdf(paint).inputs["Base Color"])

dark = k.material("iron", (0.03, 0.03, 0.03), rough=0.4, metal=1.0)
roof = k.material("roof", (0.22, 0.03, 0.02), rough=0.45, metal=0.6)
glass = k.material("lantern_glass", (0.95, 0.95, 0.95), rough=0.02, transmission=1.0, ior=1.5)
lamp = k.material("lamp", (1, 0.6, 0.3), emission=(1.0, 0.62, 0.3), strength=12)
wall = k.material("wall", (0.75, 0.73, 0.68), rough=0.8)

bpy.ops.mesh.primitive_cone_add(
    vertices=64, radius1=1.5, radius2=1.05, depth=12, location=base + Vector((0, 0, 5.5))
)
k.smooth(k.assign(k.active(), paint)).name = "TOWER"
top = base.z + 11.5
for name, r, d, z, m in (
    ("GALLERY", 1.45, 0.25, top + 0.1, dark),
    ("LANTERN", 0.8, 1.4, top + 0.95, glass),
    ("LAMP", 0.35, 0.8, top + 0.95, lamp),
):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=48, radius=r, depth=d, location=(base.x, base.y, z)
    )
    k.smooth(k.assign(k.active(), m)).name = name
bpy.ops.mesh.primitive_torus_add(
    major_radius=1.42, minor_radius=0.04, location=(base.x, base.y, top + 0.75)
)
k.assign(k.active(), dark).name = "RAIL"
bpy.ops.mesh.primitive_cone_add(
    vertices=48, radius1=1.0, radius2=0.06, depth=1.0, location=(base.x, base.y, top + 2.15)
)
k.smooth(k.assign(k.active(), roof)).name = "ROOF"
pt = bpy.data.lights.new("LANTERN_LIGHT", "POINT")
pt.energy, pt.shadow_soft_size = 400, 0.3
if hasattr(pt, "use_temperature"):
    pt.use_temperature, pt.temperature = True, 2600
lo = bpy.data.objects.new("LANTERN_LIGHT", pt)
sc.collection.objects.link(lo)
lo.location = (base.x, base.y, top + 0.95)

house = base + Vector((5.5, 3.0, 1.2))
bpy.ops.mesh.primitive_cube_add(location=house)
k.assign(k.active(), wall).name = "HOUSE"
k.active().scale = (2.6, 1.8, 1.4)
bpy.ops.mesh.primitive_cube_add(location=house + Vector((0, 0, 1.55)))
k.assign(k.active(), roof).name = "HOUSE_ROOF"
k.active().scale = (2.9, 2.1, 0.15)

# Sky + sun from the same azimuth, sun low behind the tower
world = bpy.data.worlds.new("SKY")
world.use_nodes = True
sky = world.node_tree.nodes.new("ShaderNodeTexSky")
for attr, val in (
    ("sky_type", "MULTIPLE_SCATTERING"),
    ("sun_elevation", math.radians(3.5)),
    ("sun_rotation", math.radians(a.sun_bearing)),
    ("altitude", 30.0),
    ("air_density", 1.4),
    ("ozone_density", 1.0),
    ("sun_intensity", 0.6),
):
    try:
        setattr(sky, attr, val)
    except (AttributeError, TypeError) as e:
        print(f"[skip] sky.{attr}: {e}")
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
world.node_tree.links.new(sky.outputs[0], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.35
sc.world = world
k.sun("SUN", 3.5, 180 - a.sun_bearing, 3.2, kelvin=3000, angle_deg=0.6)

if a.fog:  # with the sun under ~5 deg its long shadows cut the fog into visible bands
    k.fog("FOG", (0, -150, 2.5), (500, 170, 2.5), a.fog, (0.92, 0.94, 1.0), 0.3, falloff=False)

cam_xy = (-75.0, coast(-75.0) + 6.0)
k.camera((*cam_xy, height(*cam_xy) + 7.0), (base.x, base.y - 2, base.z + 6), lens=35, fstop=8)
k.save(a)
