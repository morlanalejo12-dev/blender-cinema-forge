# Compatibility

| Blender | Status | Notes |
| --- | --- | --- |
| 4.2 LTS (4.2.22) | tested | full `selfcheck.sh` in CI (`smoke-render.yml`), Ubuntu, CPU; no `media_type`, EEVEE = `BLENDER_EEVEE_NEXT` |
| 4.5 LTS (4.5.3) | tested | full `selfcheck.sh` in CI (`smoke-render.yml`), Ubuntu, CPU |
| 5.2 LTS (5.2.2) | tested | CI + local Windows 11, CPU; `media_type` before `file_format` |

| MCP backend | Blender | Status |
| --- | --- | --- |
| ahujasid (`mcp-for-blender` 2.3.x) | 4.2+ in this skill (the add-on declares 3.0+) | used during development with 5.2.2 |
| Official Blender Lab (`lab/blender_mcp` 1.0.3) | 5.1+ | documented, not tested with this skill |

The scene builders and the renderer never assume a pass or enum name: they probe, skip and log. If a
new build breaks something, run `selfcheck.sh` and open an issue with the log.
