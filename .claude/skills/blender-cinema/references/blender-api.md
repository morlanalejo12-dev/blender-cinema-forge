# bpy sin romper nada

- Guardá antes de `execute_blender_code`. Un error deja la sesión sucia.
- Idempotente: `if "CAM_hero" not in bpy.data.objects:` antes de crear.
- Contexto: `bpy.context.view_layer.objects.active` + `select_set(True)` para operadores.
- Colecciones: `collection.objects.link(ob)`, nunca `scene.collection.objects.link` a ciegas en 4.x.
- Modificadores: `ob.modifiers.new(name, 'SUBSURF')`, no operadores.
- Materiales: buscá nodos por tipo (`n.type == 'BSDF_PRINCIPLED'`), nunca por nombre ni índice: los nombres se traducen.
- Formato de salida en 5.x: `image_settings.media_type` antes de `file_format` (multicapa = `MULTI_LAYER_IMAGE`).
- Headless: `blender -b file.blend -P script.py -- args`, parseá después de `--`.
- Salida: `scene.render.filepath` + `write_still=True`, nunca `save_as_mainfile` dentro del loop.
- Compatibilidad: `hasattr` antes de setear atributos que cambian entre versiones (pases, `eevee`, `cycles`).
