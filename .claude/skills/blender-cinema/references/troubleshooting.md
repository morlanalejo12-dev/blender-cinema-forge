# Fallas

| Síntoma | Causa | Fix |
| --- | --- | --- |
| Render negro | Cámara fuera de escena, clip end corto, world negro | Revisar `scene.camera`, clip_end 1000, world strength |
| Fireflies | Indirect sin clamp | clamp 10, blur glossy 0.5, denoise |
| OOM | VRAM insuficiente | bajar bounces, CPU+GPU, tiles chicos |
| Texturas rosadas | Paths rotos | `bpy.ops.file.find_missing_files`, empaquetar |
| MCP no conecta | Servidor apagado, puerto ocupado | Start MCP Server, `lsof -i :9876` |
| `spawn uvx ENOENT` | PATH del cliente | ruta absoluta a uvx, `cmd /c` en Windows |
| Animación a los saltos | Keys lineales | ease in/out, revisar graph editor |
| Audio desincronizado | Offset de frames | recortar 1 frame, remuxear |
| Banding | 8-bit en degradados | master 10-bit, grain sutil |
| EXR no leído por ffmpeg | Multicapa sin `-layer` | `-layer ViewLayer.Combined` antes de `-i`; `encode_delivery.py` lo detecta solo |
| Atributo `bpy` inexistente | Cambio de API entre versiones | `hasattr` antes de setear |
