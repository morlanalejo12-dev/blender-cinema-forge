# Failures

| Symptom | Cause | Fix |
| --- | --- | --- |
| Black render | Camera outside the scene, short clip end, black world | Check `scene.camera`, clip_end 1000, world strength |
| Fireflies | Unclamped indirect light | clamp 10, glossy blur 0.5, denoise |
| Out of memory | Not enough VRAM | fewer bounces, CPU+GPU, smaller tiles |
| Pink textures | Broken paths | `bpy.ops.file.find_missing_files`, pack the file |
| MCP does not connect | Server off, port taken | Start MCP Server, check port 9876 |
| `spawn uvx ENOENT` | Client PATH | absolute path to uvx, `cmd /c` on Windows |
| Stepped animation | Linear keys | ease in/out, check the graph editor |
| Audio out of sync | Frame offset | trim one frame, remux |
| Banding | 8-bit gradients | 10-bit master, subtle grain (film only, never on plates) |
| ffmpeg cannot read EXR | Multilayer without `-layer` | `-layer ViewLayer.Combined` before `-i`; `encode_delivery.py` detects it |
| Missing `bpy` attribute | API change between versions | `hasattr` before setting |
| `build_scene.py` FAIL budget | Too many objects, materials or lights | merge objects, share materials, or `--detail rich` |
| `build_scene.py` FAIL contrast | Two layers too close in value | lighten or darken one layer by ≥ 0.25 |
| `plate_lint.py` FAIL crushed | Dark plate | lift the floor or world, or use `--profile packshot` for an intentional black background |
| Subject too small or cut | Bounding box read before the depsgraph update | `bpy.context.view_layer.update()` before framing |
