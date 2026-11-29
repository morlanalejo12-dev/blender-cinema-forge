# bpy without breaking things

- Save before `execute_blender_code`. An error leaves the session dirty.
- Idempotent: `if "CAM_hero" not in bpy.data.objects:` before creating.
- Context: `bpy.context.view_layer.objects.active` + `select_set(True)` for operators.
- Collections: `collection.objects.link(ob)`; never link to `scene.collection.objects` blindly in 4.x.
- Modifiers: `ob.modifiers.new(name, 'SUBSURF')`, not operators.
- Materials: find nodes by type (`n.type == 'BSDF_PRINCIPLED'`), never by name or index: names are translated.
- Output format in 5.x: `image_settings.media_type` before `file_format` (multilayer = `MULTI_LAYER_IMAGE`).
- After changing scale, rotation or location, call `bpy.context.view_layer.update()` before reading
  `matrix_world` or bounding boxes: they are stale until the depsgraph runs.
- Headless: `blender -b file.blend -P script.py -- args`, parse after `--`.
- Output: `scene.render.filepath` + `write_still=True`; never `save_as_mainfile` inside the loop.
- Compatibility: `hasattr` before setting attributes that change between versions (passes, `eevee`, `cycles`).
