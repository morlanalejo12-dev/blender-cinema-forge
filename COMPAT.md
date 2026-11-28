# Compatibilidad

| Blender | Estado | Notas |
| --- | --- | --- |
| 4.2 LTS (4.2.22) | probado | `selfcheck.sh` completo en CI (`smoke-render.yml`), Ubuntu, CPU; sin `media_type`, EEVEE = `BLENDER_EEVEE_NEXT` |
| 4.5 LTS (4.5.3) | probado | `selfcheck.sh` completo en CI (`smoke-render.yml`), Ubuntu, CPU |
| 5.2 LTS (5.2.2) | probado | CI + Windows 11 local, CPU; `media_type` antes de `file_format` |

| Backend MCP | Blender | Estado |
| --- | --- | --- |
| ahujasid (`mcp-for-blender` 2.3.x) | 4.2+ en esta skill (el addon declara 3.0+) | usado en el desarrollo con 5.2.2 |
| Oficial Blender Lab (`lab/blender_mcp` 1.0.3) | 5.1+ | documentado, no probado con esta skill |

El skeleton y el renderer nunca asumen un nombre de pase o de enum: prueban, saltean y loguean.
Si una build nueva rompe algo, corré `selfcheck.sh` y abrí un issue con el log.
