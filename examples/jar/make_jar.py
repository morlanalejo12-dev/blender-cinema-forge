"""Demo jar for the orbit options: a glass jar of marmalade with a paper label on one side.

blender -b --factory-startup -P examples/jar/make_jar.py -- --out examples/jar/jar.glb
    [--no-label]  the same jar without label or ink (nothing says where the front is)
    [--marker]    adds an empty named FRONT on the label side (a front given by the file)

The label faces +X, not the default camera at -Y, so the front has to be found. Materials named
"Label" and "Label Ink" mark it: forge.py --options finds them after import. The mark is the
word FORGE in 5x7 block letters, large enough to read at 640 px.
"""

import argparse
import math
import sys

import bmesh
import bpy

R = 0.30  # jar radius, metres
H = 0.46  # glass height
FRONT_AZ = 90.0  # degrees; 0 = -Y, +90 = +X
LABEL = (0.10, 0.34, 62.0)  # bottom z, top z, half width in degrees
CELL = 0.014  # one block of the letters, metres
FONT = {
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
}


def material(name, rgb, rough, metal=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    # thin see-through glass: light reaches the fill (refraction would not, cheaply)
    if alpha < 1.0:
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        else:
            m.blend_method = "BLEND"
    m.diffuse_color = (*rgb, alpha)
    return m


def on_jar(radius, offset_deg, z):
    """Point on the jar at an angle from the front; + offsets read left to right from the front."""
    a = math.radians(FRONT_AZ + offset_deg)
    return (radius * math.sin(a), -radius * math.cos(a), z)


def mesh_object(name, bm, mat):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def cylinder(name, radius, z0, z1, mat, cap_top=True, cap_bottom=True, seg=96):
    bm = bmesh.new()
    bot = [bm.verts.new((radius * math.cos(t), radius * math.sin(t), z0)) for t in _ring(seg)]
    top = [bm.verts.new((radius * math.cos(t), radius * math.sin(t), z1)) for t in _ring(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    if cap_bottom:
        bm.faces.new(list(reversed(bot)))
    if cap_top:
        bm.faces.new(top)
    return mesh_object(name, bm, mat)


def _ring(seg):
    return [2 * math.pi * i / seg for i in range(seg)]


def label_band(mat):
    z0, z1, half = LABEL
    bm = bmesh.new()
    n = 64
    cols = [
        (bm.verts.new(on_jar(R + 0.003, a, z0)), bm.verts.new(on_jar(R + 0.003, a, z1)))
        for a in (-half + 2 * half * i / n for i in range(n + 1))
    ]
    for (b0, t0), (b1, t1) in zip(cols, cols[1:], strict=False):
        bm.faces.new((b0, b1, t1, t0))
    return mesh_object("Label", bm, mat)


def ink(mat):
    """FORGE in block letters, centred on the label, plus a bar above and below."""
    z0, z1, half = LABEL
    r = R + 0.005
    word = "FORGE"
    width = (len(word) * 5 + (len(word) - 1)) * CELL
    height = 7 * CELL
    zc = (z0 + z1) / 2
    bm = bmesh.new()

    def quad(u0, u1, v0, v1):
        a0, a1 = math.degrees(u0 / r), math.degrees(u1 / r)
        vs = [bm.verts.new(on_jar(r, a, v)) for a, v in ((a0, v0), (a1, v0), (a1, v1), (a0, v1))]
        bm.faces.new(vs)

    for k, ch in enumerate(word):
        for row, bits in enumerate(FONT[ch]):
            for col, bit in enumerate(bits):
                if bit == "1":
                    u = -width / 2 + (k * 6 + col) * CELL
                    v = zc + height / 2 - (row + 1) * CELL
                    quad(u, u + CELL, v, v + CELL)
    bar = math.radians(half - 6) * r
    for v in (zc + height / 2 + 0.02, zc - height / 2 - 0.02 - 0.012):
        steps = 24
        for i in range(steps):
            quad(-bar + 2 * bar * i / steps, -bar + 2 * bar * (i + 1) / steps, v, v + 0.012)
    return mesh_object("Label_ink", bm, mat)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-label", action="store_true")
    ap.add_argument("--marker", action="store_true")
    a = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    glass = material("Glass", (0.92, 0.95, 0.94), 0.05, alpha=0.18)
    jam = material("Jam", (0.80, 0.30, 0.04), 0.25)
    lid = material("Lid", (0.80, 0.62, 0.30), 0.3, metal=1.0)
    shell = cylinder("Jar", R, 0.0, H, glass, cap_top=False)
    solid = shell.modifiers.new("wall", "SOLIDIFY")
    solid.thickness, solid.offset = 0.012, -1
    cylinder("Jam", R - 0.016, 0.014, H - 0.07, jam)
    cylinder("Lid", R + 0.012, H - 0.02, H + 0.075, lid)
    if not a.no_label:
        label_band(material("Label", (0.93, 0.87, 0.72), 0.55))
        ink(material("Label Ink", (0.04, 0.07, 0.20), 0.4))
    if a.marker:
        front = bpy.data.objects.new("FRONT", None)
        front.location = on_jar(R + 0.2, 0.0, H / 2)
        bpy.context.scene.collection.objects.link(front)
    bpy.ops.export_scene.gltf(  # export_apply bakes the glass wall's solidify
        filepath=a.out, export_format="GLB", use_selection=False, export_apply=True
    )
    print(f"jar -> {a.out} (label: {'no' if a.no_label else 'yes'}, FRONT marker: {a.marker})")


main()
