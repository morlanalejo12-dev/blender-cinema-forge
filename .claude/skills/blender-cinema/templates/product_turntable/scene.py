"""Product turntable: glass bottle with amber liquid and gold cap on a black plate.

blender -b --factory-startup -P scene.py -- --out scene.blend [--res 1280x720 --samples 64]
Then: apply_preset.py --camera orbit_clean --look clean_commercial --target BOTTLE --animate
"""

import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scene_kit as k  # noqa: E402

a = k.args()
sc = k.setup(a)
k.world_color((0.004, 0.004, 0.005))

glass = k.material("glass", (0.97, 0.97, 0.97), rough=0.02, transmission=1.0, ior=1.5)
amber = k.material("amber", (0.85, 0.42, 0.08), rough=0.0, transmission=1.0, ior=1.33)
gold = k.material("gold", (1.0, 0.74, 0.32), rough=0.18, metal=1.0)
plate = k.material("plate", (0.05, 0.05, 0.055), rough=0.32, metal=1.0)
floor = k.material("floor", (0.012, 0.012, 0.013), rough=0.38)  # not pure black: plates need detail

bpy.ops.mesh.primitive_plane_add(size=60)
k.assign(k.active(), floor).name = "FLOOR"

pivot = bpy.data.objects.new("TURNTABLE", None)
sc.collection.objects.link(pivot)

bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.05, depth=0.06, location=(0, 0, 0.03))
disc = k.smooth(k.assign(k.active(), plate))
disc.name = "PLATE"
k.mod(disc, "BEVEL", width=0.012, segments=3)

bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0.5))
body = k.active()
body.name = "BOTTLE"
body.scale = (0.3, 0.17, 0.44)
k.mod(body, "BEVEL", width=0.07, segments=8, affect="EDGES")
k.mod(body, "SUBSURF", levels=1, render_levels=2)
k.smooth(k.assign(body, glass))

bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0.4))
liquid = k.active()
liquid.name = "LIQUID"
liquid.scale = (0.26, 0.13, 0.31)
k.mod(liquid, "BEVEL", width=0.05, segments=6, affect="EDGES")
k.smooth(k.assign(liquid, amber))

bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.07, depth=0.08, location=(0, 0, 0.98))
k.smooth(k.assign(k.active(), glass)).name = "NECK"
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.13, depth=0.24, location=(0, 0, 1.13))
cap = k.smooth(k.assign(k.active(), gold))
cap.name = "CAP"
k.mod(cap, "BEVEL", width=0.02, segments=4)

txt = bpy.data.curves.new("LABEL", "FONT")
txt.body, txt.size, txt.extrude = "FORGE", 0.13, 0.004
txt.align_x, txt.align_y = "CENTER", "CENTER"
label = bpy.data.objects.new("LABEL", txt)
sc.collection.objects.link(label)
label.location = (0, -0.172, 0.55)
label.rotation_euler = (math.radians(90), 0, 0)
label.data.materials.append(gold)

for ob in (disc, body, liquid, cap, label, bpy.data.objects["NECK"]):
    ob.parent = pivot
pivot.rotation_euler.z = 0
pivot.keyframe_insert("rotation_euler", index=2, frame=sc.frame_start)
pivot.rotation_euler.z = math.radians(90)
pivot.keyframe_insert("rotation_euler", index=2, frame=sc.frame_end)
for fc in getattr(pivot.animation_data.action, "fcurves", []):
    for kp in fc.keyframe_points:
        kp.interpolation = "LINEAR"  # a turntable runs at constant speed

target = (0, 0, 0.6)
k.area("KEY", (-2.6, -2.2, 2.6), target, 450, (2.0, 2.0), 5600)
product = bpy.data.collections.new("PRODUCT")  # light-linking receivers, not in the scene tree
for ob in (body, liquid, cap, label, bpy.data.objects["NECK"]):
    product.objects.link(ob)
for name, x in (("STRIP_L", -2.2), ("STRIP_R", 2.2)):  # edge lights for the glass
    strip = k.area(name, (x, 1.6, 1.0), target, 260, (0.25, 2.6), 6500)
    if hasattr(strip, "light_linking"):  # Blender 4.0+: strips light the bottle, not the floor
        strip.light_linking.receiver_collection = product
back = k.area("BACK", (0, 2.4, 0.45), (0, 0, 0.45), 8, (1.8, 1.3), 3400)  # radiance ~1.1
back.visible_camera = False  # only seen through the glass: the amber glows
if hasattr(back, "light_linking"):
    back.light_linking.receiver_collection = product
k.area("RIM_GOLD", (2.4, -0.6, 1.8), target, 180, (0.6, 0.6), 3800)
k.area("TOP", (0, 0, 3.2), target, 120, (1.2, 1.2), 6000)

k.camera((0, -4.0, 1.4), target, lens=50, fstop=2.8)
k.save(a)
