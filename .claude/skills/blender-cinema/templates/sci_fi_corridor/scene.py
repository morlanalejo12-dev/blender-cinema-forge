"""Sci-fi corridor: modular octagonal hallway, cyan light strips, amber accents, light haze.

blender -b --factory-startup -P scene.py -- --out scene.blend [--res 1920x1080 --samples 128]
One 2 m module built with bmesh, repeated with an Array modifier. No external assets.
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scene_kit as k  # noqa: E402

a = k.args()
sc = k.setup(a)
k.world_color((0.0, 0.0, 0.0))
MODULE, COUNT, R_IN, R_OUT = 2.0, 14, 2.1, 2.45


def octagon(r, y):
    # 22.5 deg offset: flat floor and flat ceiling
    return [
        Vector(
            (
                r * math.cos(math.radians(22.5 + 45 * i)),
                y,
                r * math.sin(math.radians(22.5 + 45 * i)) + r * 0.92,
            )
        )
        for i in range(8)
    ]


def mesh_object(name, build, *mats):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    build(bm)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    for m in mats:
        me.materials.append(m)
    k.mod(
        ob,
        "ARRAY",
        count=COUNT,
        use_relative_offset=False,
        use_constant_offset=True,
        constant_offset_displace=(0, MODULE, 0),
    )
    return ob


def tube(bm):  # inner skin of the module, normals facing in
    a0 = [bm.verts.new(v) for v in octagon(R_IN, 0.0)]
    a1 = [bm.verts.new(v) for v in octagon(R_IN, MODULE)]
    for i in range(8):
        j = (i + 1) % 8
        f = bm.faces.new((a0[i], a0[j], a1[j], a1[i]))
        f.material_index = 1 if i in (5, 6) else 0  # floor faces get the grating


def rib(bm):  # octagonal frame at the start of the module
    for y0, y1 in ((0.0, 0.25),):
        rings = [
            [bm.verts.new(v) for v in octagon(r, y)] for r in (R_IN - 0.12, R_OUT) for y in (y0, y1)
        ]
        inner0, inner1, outer0, outer1 = rings
        for i in range(8):
            j = (i + 1) % 8
            bm.faces.new((inner0[i], inner1[i], inner1[j], inner0[j]))
            bm.faces.new((outer0[i], outer0[j], outer1[j], outer1[i]))
            bm.faces.new((inner0[i], inner0[j], outer0[j], outer0[i]))
            bm.faces.new((inner1[i], outer1[i], outer1[j], inner1[j]))


def strips(bm):  # thin light bars along the upper corners
    for i in (1, 2):
        p, q = octagon(R_IN - 0.02, 0.35)[i], octagon(R_IN - 0.02, MODULE - 0.1)[i]
        mid = (p + q) / 2
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res["verts"]:
            v.co = Vector((v.co.x * 0.06, v.co.y * (MODULE - 0.45), v.co.z * 0.03)) + mid


def accents(bm):  # small amber markers low on the walls
    for i in (4, 7):
        p = octagon(R_IN - 0.02, 1.1)[i]
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res["verts"]:
            v.co = Vector((v.co.x * 0.04, v.co.y * 0.5, v.co.z * 0.08)) + p + Vector((0, 0, 0.35))


panel = k.material("panel", (0.09, 0.1, 0.11), rough=0.42, metal=0.7)
bricks = k.node(panel, "ShaderNodeTexBrick")
bricks.inputs["Scale"].default_value = 1.6
bricks.inputs["Mortar Size"].default_value = 0.012
pbump = k.node(panel, "ShaderNodeBump")
pbump.inputs["Strength"].default_value = 0.6
pbump.invert = True
k.link(panel, bricks.outputs["Fac"], pbump.inputs["Height"])
k.link(panel, pbump.outputs["Normal"], k.bsdf(panel).inputs["Normal"])

grate = k.material("grate", (0.05, 0.05, 0.055), rough=0.3, metal=0.9)
checker = k.node(grate, "ShaderNodeTexChecker")
checker.inputs["Scale"].default_value = 40.0
gbump = k.node(grate, "ShaderNodeBump")
gbump.inputs["Strength"].default_value = 0.4
k.link(grate, checker.outputs["Fac"], gbump.inputs["Height"])
k.link(grate, gbump.outputs["Normal"], k.bsdf(grate).inputs["Normal"])

frame = k.material("frame", (0.025, 0.027, 0.03), rough=0.35, metal=0.9)
cyan = k.material("cyan", (0.2, 0.85, 0.95), emission=(0.21, 0.84, 0.91), strength=14)
amber = k.material("amber", (1.0, 0.6, 0.24), emission=(1.0, 0.5, 0.15), strength=3.5)

mesh_object("TUBE", tube, panel, grate)
mesh_object("RIBS", rib, frame)
mesh_object("STRIPS", strips, cyan)
mesh_object("ACCENTS", accents, amber)

end = MODULE * COUNT
bpy.ops.mesh.primitive_plane_add(
    size=1, location=(0, end - 0.05, R_IN * 0.92), rotation=(math.radians(90), 0, 0)
)
door = k.active()
door.name = "DOOR"
door.scale = (2.0, 3.2, 1)
door.data.materials.append(
    k.material("door", (1.0, 0.55, 0.2), emission=(1.0, 0.55, 0.2), strength=2.5)
)

k.fog("HAZE", (0, end / 2, R_IN), (R_OUT, end / 2, R_IN * 1.1), 0.05, (0.8, 0.9, 1.0), 0.4)
k.camera((0.35, 0.8, 1.55), (0, end * 0.6, 1.75), lens=18, fstop=4, focus=12)
k.save(a)
