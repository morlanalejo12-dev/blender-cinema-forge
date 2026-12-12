"""Dress the bottle proxy for the appearance reference. Run on pack/scene.blend before still.py."""

import bpy

scene = bpy.context.scene
proxy = scene.objects["SUBJECT"]
base_z = proxy.location.z - proxy.dimensions.z / 2
width, depth, height = proxy.dimensions
center_x, center_y = proxy.location.x, proxy.location.y
proxy.hide_render = True


def finish(name, color, roughness, metallic=0.0, transmission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    inputs = mat.node_tree.nodes.get("Principled BSDF").inputs
    inputs["Base Color"].default_value = (*color, 1.0)
    inputs["Roughness"].default_value = roughness
    inputs["Metallic"].default_value = metallic
    inputs["Transmission Weight"].default_value = transmission
    inputs["IOR"].default_value = 1.48
    return mat


def bottle_part(name, size, bottom, bevel, material):
    bpy.ops.mesh.primitive_cube_add(location=(center_x, center_y, bottom + size[2] / 2))
    part = bpy.context.object
    part.name = name
    part.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    edge = part.modifiers.new("Rounded glass edges", "BEVEL")
    edge.width = bevel
    edge.segments = 6
    part.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    part.data.materials.append(material)


glass = finish("Amber glass", (0.87, 0.43, 0.13), 0.10, transmission=0.93)
brass = finish("Brushed brass", (0.65, 0.40, 0.14), 0.24, metallic=0.86)
cap = finish("Satin black cap", (0.016, 0.019, 0.022), 0.22, metallic=0.36)

bottle_part("Flacon", (width, depth * 0.72, height * 0.79), base_z, 0.045, glass)
bottle_part("Collar", (0.18, 0.16, height * 0.05), base_z + height * 0.79, 0.009, brass)
bottle_part("Cap", (0.24, 0.19, height * 0.16), base_z + height * 0.84, 0.015, cap)
