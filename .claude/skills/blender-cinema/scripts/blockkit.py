"""Blockout kit: the primitives a Seedance blockout is made of. Runs inside Blender.

    import blockkit as bk
    sc = bk.scene(seconds=15, fps=24, res=(1280, 720))
    bk.sky(sc, [(0, (0.55, 0.6, 0.66)), (15, (0.2, 0.3, 0.5))])   # sky colour over time
    bk.sun(sc, direction=(-1, 0.3, -0.5), energy=3, color=(1, 0.9, 0.8))
    hero = bk.person(sc, "HERO", bk.mat("grey", (0.45, 0.45, 0.45)), (0, 0, 0))
    bk.walk(hero, [(0, (0, 0, 0)), (4, (0, 6, 0))], bob=0.04)

Everything is plain geometry with simple real colours: the video model takes layout, scale and
motion from it and invents the look. Keep helpers out of the render (empties are invisible).
"""

from __future__ import annotations

import math
import random

import bpy
from mathutils import Matrix, Vector

FPS = 24


def sec(s, fps=None):
    return int(round(s * (fps or FPS))) + 1


def scene(seconds, fps=24, res=(1280, 720)):
    """Empty scene with the timeline set: seconds * fps frames."""
    global FPS
    FPS = fps
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps, sc.frame_start, sc.frame_end = fps, 1, int(round(seconds * fps))
    sc.render.resolution_x, sc.render.resolution_y = res
    return sc


def mat(name, rgb, rough=0.6, emit=0.0, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*rgb, 1)
    return m


def _finish(o, name, material, parent):
    o.name = name
    if material:
        o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def box(name, loc, size, material=None, parent=None, rot=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.scale = size
    if rot:
        o.rotation_euler = rot
    return _finish(o, name, material, parent)


def cyl(name, loc, radius, depth, material=None, parent=None, verts=24, rot=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc)
    o = bpy.context.object
    if rot:
        o.rotation_euler = rot
    return _finish(o, name, material, parent)


def sphere(name, loc, radius, material=None, parent=None):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=loc)
    return _finish(bpy.context.object, name, material, parent)


def cone(name, loc, r1, r2, depth, material=None, parent=None, verts=24):
    bpy.ops.mesh.primitive_cone_add(
        vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc
    )
    return _finish(bpy.context.object, name, material, parent)


def empty(sc, name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    sc.collection.objects.link(e)
    e.location, e.parent = loc, parent
    return e


def key(ob, s, loc=None, rot=None, scale=None):
    """Keyframe at second s."""
    f = sec(s)
    for attr, v in (("location", loc), ("rotation_euler", rot), ("scale", scale)):
        if v is not None:
            setattr(ob, attr, v)
            ob.keyframe_insert(attr, frame=f)


def drive(ob, at, start=0.0, end=None, step=1):
    """Key the location from an anchor function of time (camrig.path), every `step` frames."""
    end = bpy.context.scene.frame_end if end is None else sec(end)
    for f in range(sec(start), end + 1, step):
        ob.location = at((f - 1) / FPS)
        ob.keyframe_insert("location", frame=f)


def visible(ob, ranges):
    """Render-visible only inside the (start, end) second ranges."""
    edges = [(1, True)]
    for a, b in ranges:
        edges += [(sec(a), False), (sec(b), True)]
    for f, hide in sorted(edges, key=lambda e: e[0]):
        ob.hide_render = hide
        ob.keyframe_insert("hide_render", frame=f)


def sky(sc, colours):
    """World colour over time: [(second, (r, g, b)), ...]."""
    w = bpy.data.worlds.new("sky")
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    for s, col in colours:
        bg.inputs[0].default_value = (*col, 1)
        bg.inputs[0].keyframe_insert("default_value", frame=sec(s))
    sc.world = w
    return w


def sun(sc, direction=(-1, 0.3, -0.5), energy=3.0, color=(1, 0.95, 0.9), softness=10.0):
    bpy.ops.object.light_add(type="SUN")
    s = bpy.context.object
    s.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    s.data.energy, s.data.angle, s.data.color = energy, math.radians(softness), color
    return s


def ground(name, size, material, z=0.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    return _finish(bpy.context.object, name, material, None)


def mist(name, center, size, density=0.0015, color=(0.85, 0.9, 0.95)):
    """Light mist for depth: a bounded volume. (An Eevee world volume is unbounded: black render.)"""
    m = bpy.data.materials.new(f"{name}_mat")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"))
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Density"].default_value = density
    v.inputs["Color"].default_value = (*color, 1)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    nt.links.new(v.outputs[0], out.inputs["Volume"])
    return box(name, center, size, m)


def person(sc, name, material, loc, yaw=0.0, height=1.8):
    """Grey humanoid proxy, origin at the feet, facing +Y before yaw. No face, no fingers."""
    k = height / 1.8
    root = empty(sc, name, loc)
    root.rotation_euler.z = yaw
    box(f"{name}_legs", (0, 0, 0.45 * k), (0.34 * k, 0.22 * k, 0.9 * k), material, root)
    box(f"{name}_torso", (0, 0, 1.2 * k), (0.46 * k, 0.28 * k, 0.62 * k), material, root)
    sphere(f"{name}_head", (0, 0, 1.65 * k), 0.13 * k, material, root)
    box(f"{name}_arms", (0, 0.2 * k, 1.3 * k), (0.5 * k, 0.4 * k, 0.12 * k), material, root)
    return root


def walk(ob, path, bob=0.04, step=0.4):
    """Move along [(second, (x, y, z)), ...] with a small vertical bob per step."""
    path = sorted(path)
    for (s0, p0), (s1, p1) in zip(path, path[1:], strict=False):
        n = max(1, int((s1 - s0) / step))
        for i in range(n + 1):
            u = i / n
            p = Vector(p0).lerp(Vector(p1), u)
            p.z += bob if i % 2 else 0.0
            key(ob, s0 + (s1 - s0) * u, loc=p)


def fall(ob, s, duration=0.5, side=1):
    """Topple to the ground: slow motion is a longer duration."""
    yaw = ob.rotation_euler.z
    key(ob, s, rot=(0, 0, yaw))
    key(ob, s + duration, rot=(side * math.radians(88), 0, yaw))


def lattice_tower(name, center, half, height, material, step=5.0, beam=0.3):
    """Square steel lattice: four columns and a ring of beams every `step` metres."""
    cx, cy = center
    parts = []
    for x in (cx - half, cx + half):
        for y in (cy - half, cy + half):
            parts.append(
                box(f"{name}_col", (x, y, height / 2), (beam * 1.5, beam * 1.5, height), material)
            )
    z = step
    while z < height:
        parts.append(box(f"{name}_bx", (cx, cy - half, z), (2 * half, beam, beam), material))
        parts.append(box(f"{name}_bx", (cx, cy + half, z), (2 * half, beam, beam), material))
        parts.append(box(f"{name}_by", (cx - half, cy, z), (beam, 2 * half, beam), material))
        parts.append(box(f"{name}_by", (cx + half, cy, z), (beam, 2 * half, beam), material))
        z += step
    return parts


def billow(name, center, start, count=16, reach=(18, 40), size=(16, 24), late=(30, 42), seed=1):
    """Smoke or dust that bursts out at `start` seconds and keeps growing."""
    rnd = random.Random(seed)
    m = mat(f"{name}_mat", (0.78, 0.76, 0.74), rough=1.0)
    puffs = []
    for i in range(count):
        a = i / count * 2 * math.pi
        d = rnd.uniform(*reach)
        p = sphere(f"{name}{i:02d}", center, 1.0, m)
        c = Vector(center)
        key(p, 0, loc=c, scale=(0.01,) * 3)
        key(p, start, loc=c, scale=(0.01,) * 3)
        key(
            p,
            start + 1.5,
            loc=c + Vector((math.cos(a) * d, math.sin(a) * d, 8)),
            scale=(rnd.uniform(*size),) * 3,
        )
        key(p, start + 10, loc=c + Vector((math.cos(a) * d * 1.8, math.sin(a) * d * 1.8, 22)),
            scale=(rnd.uniform(*late),) * 3)  # fmt: skip
        puffs.append(p)
    return puffs


def trail(name, points, end, grow=(8, 18)):
    """A trail left behind: [(second, (x, y, z)), ...], each puff appears when passed."""
    m = mat(f"{name}_mat", (0.8, 0.78, 0.76), rough=1.0)
    for i, (s, p) in enumerate(points):
        t = sphere(f"{name}{i:02d}", p, 1.0, m)
        key(t, 0, scale=(0.01,) * 3)
        key(t, max(0.0, s - 0.04), scale=(0.01,) * 3)
        key(t, s + 0.6, scale=(grow[0], grow[0], grow[0] * 1.7))
        key(t, end, scale=(grow[1], grow[1], grow[1] * 1.3))


def cloud_layer(name, z, area=900, count=140, seed=11):
    """A layer of flattened cloud blobs between z and z + 30 m, for punch-through shots."""
    rnd = random.Random(seed)
    m = mat(f"{name}_mat", (0.92, 0.92, 0.94), rough=1.0)
    for i in range(count):
        c = sphere(
            f"{name}{i:03d}",
            (rnd.uniform(-area, area), rnd.uniform(-area, area), z + rnd.uniform(0, 30)),
            1.0,
            m,
        )
        c.scale = (rnd.uniform(40, 110), rnd.uniform(40, 110), rnd.uniform(10, 18))


def scatter(name, count, region, sizes, material, keep_clear=(), seed=7, z=0.3):
    """Boxes scattered in a region (floes, rocks, debris), avoiding keep-clear discs [(x, y, r)]."""
    rnd = random.Random(seed)
    (x0, x1), (y0, y1) = region
    out = []
    for i in range(count):
        p = (rnd.uniform(x0, x1), rnd.uniform(y0, y1))
        if any(math.dist(p, (cx, cy)) < r for cx, cy, r in keep_clear):
            continue
        s = rnd.uniform(*sizes)
        o = box(
            f"{name}{i:02d}",
            (*p, z),
            (s, s * rnd.uniform(0.6, 1.3), rnd.uniform(0.3, 0.4) * s),
            material,
        )
        o.rotation_euler.z = rnd.uniform(0, math.pi)
        out.append(o)
    return out


def pivot_mesh(ob, offset):
    """Move the mesh so the object's origin sits at `offset` of its unit cube (e.g. a bottom edge)."""
    ob.data.transform(Matrix.Translation(offset))
