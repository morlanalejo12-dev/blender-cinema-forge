# MCP backends

Two MCP servers can drive Blender. Pick one **at the start of the task** and do not switch midway: each
has its own add-on, protocol and tools, and both listen on port 9876 by default, so two active add-ons
collide.

| | ahujasid (default) | Official Blender Lab |
| --- | --- | --- |
| Package | `mcp-for-blender` (PyPI, Siddharth Ahuja) | `lab/blender_mcp` on projects.blender.org |
| Blender | The add-on declares 3.0+; the skill requires 4.2+. MCP used with 5.2.2 (the 4.2/4.5/5.2 CI does not use MCP) | 5.1+ |
| Add-on | `uvx mcp-for-blender install-addon` | Extension `mcp-1.0.3.zip` from blender.org/lab |
| Server | `uvx mcp-for-blender` | `.mcpb` bundle or an install from source |
| Licence | GPL-3.0-or-later from 2.4.0 (2026-11-29); MIT up to 2.3.4 (github.com/ahujasid/mcp-for-blender) | GPL-3.0 |
| Extras | Assets (Poly Haven, Sketchfab, Poly Pizza), 3D generation, `look`; from 2.4.0 paid `generate_image` / `generate_video` (fal or Premium) | Bundled API and manual docs, background mode (`_for_cli`) |
| Safety | `BLENDER_MCP_SAFE_MODE=1` validates code before sending it | No guards: the official site recommends a VM |

Sources, read on 2026-11-28 (ahujasid licence and 2.4.0 tools re-read on 2026-11-29 from its README and `LICENSE-MIT`): <https://www.blender.org/lab/mcp-server/> and the generated listing
`readme_tools.rst` in <https://projects.blender.org/lab/blender_mcp>. The ahujasid names are the ones
`mcp-for-blender` 2.3.x exposed while connected in the session that wrote this file.

## Capabilities and real names

The skill asks for **capabilities**. Names change between backends and versions: find the tool by what
it does and confirm the name against the list the server publishes when it connects.

| Capability | ahujasid | Official | Returns |
| --- | --- | --- | --- |
| Add-on status and version | `get_addon_status` | `get_blendfile_summary_path_info` (path, saved, backups) | JSON |
| Inspect the scene | `get_scene_info` | `get_objects_summary`, `get_blendfile_summary_datablocks` | JSON |
| Detail of one object | none (use code) | `get_object_detail_summary` | JSON |
| Run code in the open session | `execute_blender_code` | `execute_blender_code` | Text or error |
| Run code in a background Blender | none | `execute_blender_code_for_cli` | Text or error |
| Look at the result | `look` | `get_screenshot_of_area_as_image`, `get_screenshot_of_window_as_image` | PNG image |
| Quick render to disk | none (code + `still.py`) | `render_thumbnail_to_path`, `render_viewport_to_path` | File path |
| Missing files | none (`validate_scene.py`) | `get_blendfile_summary_missing_files` | List |
| API documentation | none | `get_python_api_docs`, `search_api_docs`, `search_manual_docs` | Text |
| Search and import assets | `search_assets`, `import_asset` | none | JSON with the imported object |
| Generate a model | `generate_3d` | none | Object in the scene |

What neither does for the skill: plates, final renders, encoding and QC. Those always go through
headless `bpy` and the scripts in `scripts/`, with either backend.

## How to choose

- Blender < 5.1, or you need assets or generation: **ahujasid**.
- Blender 5.1+, you want the API docs at hand or you analyse files: **official**.
- `BLENDER_MCP_BACKEND=ahujasid|official|auto` tells `doctor.py` which one you expect. In `auto` it
  decides by Blender version and, since the port cannot tell them apart, falls back to ahujasid.
