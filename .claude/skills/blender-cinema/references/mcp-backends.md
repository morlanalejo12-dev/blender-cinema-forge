# Backends MCP

Dos servidores MCP pueden manejar Blender. Elegí uno **al empezar la tarea** y no lo cambies a mitad:
cada uno tiene su addon, su protocolo y sus herramientas, y ambos escuchan por defecto en el puerto
9876, así que dos addons activos a la vez se pisan.

| | ahujasid (por defecto) | Oficial de Blender Lab |
| --- | --- | --- |
| Paquete | `mcp-for-blender` (PyPI, Siddharth Ahuja) | `lab/blender_mcp` en projects.blender.org |
| Blender | El addon declara 3.0+; la skill exige 4.2+. MCP usado con 5.2.2 (el CI de 4.2/4.5/5.2 no usa MCP) | 5.1+ |
| Addon | `uvx mcp-for-blender install-addon` | Extensión `mcp-1.0.3.zip` desde blender.org/lab |
| Servidor | `uvx mcp-for-blender` | Bundle `.mcpb` o instalación desde el código |
| Licencia | ver el repo del autor | GPL-3.0 |
| Extras | Assets (Poly Haven, Sketchfab, Poly Pizza), generación 3D, `look` | Docs de la API y del manual incluidos, modo background (`_for_cli`) |
| Seguridad | `BLENDER_MCP_SAFE_MODE=1` valida el código antes de enviarlo | Sin guardas: el sitio oficial recomienda una VM |

Fuentes, leídas el 2026-11-28: <https://www.blender.org/lab/mcp-server/> y el listado generado
`readme_tools.rst` de <https://projects.blender.org/lab/blender_mcp>. Los nombres de ahujasid son los
que expone `mcp-for-blender` 2.3.x conectado en la sesión que escribió este archivo.

## Capacidades y nombres reales

La skill pide **capacidades**. Los nombres cambian entre backends y entre versiones: buscá la
herramienta por lo que hace y confirmá el nombre con la lista que publica el servidor al conectarse.

| Capacidad | ahujasid | Oficial | Qué devuelve |
| --- | --- | --- | --- |
| Estado del addon y versión | `get_addon_status` | `get_blendfile_summary_path_info` (ruta, guardado, backups) | JSON |
| Inspeccionar la escena | `get_scene_info` | `get_objects_summary`, `get_blendfile_summary_datablocks` | JSON |
| Detalle de un objeto | — (se hace con código) | `get_object_detail_summary` | JSON |
| Ejecutar código en la sesión abierta | `execute_blender_code` | `execute_blender_code` | Texto o error |
| Ejecutar código en un Blender de fondo | — | `execute_blender_code_for_cli` | Texto o error |
| Ver el resultado | `look` | `get_screenshot_of_area_as_image`, `get_screenshot_of_window_as_image` | Imagen PNG |
| Render rápido a disco | — (código + `render_sequence.py`) | `render_thumbnail_to_path`, `render_viewport_to_path` | Ruta del archivo |
| Archivos faltantes | — (`validate_scene.py`) | `get_blendfile_summary_missing_files` | Lista |
| Documentación de la API | — | `get_python_api_docs`, `search_api_docs`, `search_manual_docs` | Texto |
| Buscar e importar assets | `search_assets`, `import_asset` | — | JSON con el objeto importado |
| Generar un modelo | `generate_3d` | — | Objeto en escena |

Lo que ninguno hace por la skill: renders finales, encoding y QC. Eso va siempre por `bpy` headless y
los scripts de `scripts/`, con cualquiera de los dos backends.

## Cómo elegir

- Blender < 5.1, o necesitás assets o generación: **ahujasid**.
- Blender 5.1+, querés la documentación de la API a mano o trabajás en análisis de archivos: **oficial**.
- `BLENDER_MCP_BACKEND=ahujasid|official|auto` le dice a `doctor.py` cuál esperás. En `auto` decide por
  la versión de Blender y, como el puerto no los distingue, cae en ahujasid.
