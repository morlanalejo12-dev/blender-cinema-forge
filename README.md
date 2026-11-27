# Blender Cinema Forge

Skill de Claude Code para producción de video 3D cinematográfico de punta a punta en Blender:
brief, shotlist, previz, blockout, lookdev, iluminación, animación, render GPU, comp, sonido,
QC y encoding de entrega. MCP para autoría interactiva, `bpy` headless para render determinista.

[![CI](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/ci.yml/badge.svg)](../../actions)
![Blender](https://img.shields.io/badge/blender-4.2%2B-orange)
![License](https://img.shields.io/badge/license-MIT-blue)

## Qué hace

- Convierte una idea en un shotlist validado contra JSON Schema antes de tocar geometría.
- Construye escenas con estándares de cine: AgX, 24/25 fps, shutter 180°, ópticas reales, tres puntos.
- Renderiza por frames con reanudación, EXR 32-bit multicapa y presupuesto de tiempo por shot.
- QC automático: frames negros, congelados, resolución, fps, loudness LUFS, sync de audio.
- Entrega master ProRes 422 HQ + H.264 CRF 16 + WebM VP9 + contact sheet.
- Baja assets CC0 con manifiesto de licencias y verificación de integridad.

## Instalación

Pegá [`prompts/install.md`](prompts/install.md) en Claude Code. O manual:

```bash
uvx mcp-for-blender install-addon
claude mcp add blender uvx mcp-for-blender
cp -r .claude/skills/blender-cinema ~/.claude/skills/
python3 .claude/skills/blender-cinema/scripts/doctor.py --strict
```

En Blender: `N` → **MCP for Blender** → **Start MCP Server**. Un solo cliente conectado.

## Uso

```
/blender-cinema
Filmá un plano de 6s: dron orbital sobre un faro de 1920 en un acantilado, niebla, atardecer.
```

## Pipeline

brief → shotlist → animatic → blockout → lookdev → animación → luz → render → comp → sonido → QC → entrega

Cuatro gates (G1 shotlist, G2 animatic, G3 pre-final, G4 entrega). Nada avanza sin pasar el gate.

## Assets y licencias

Poly Haven y ambientCG (CC0), Poly Pizza (CC0), Kenney (CC0), Sketchfab CC-BY con atribución
automática en `CREDITS.md`. Detalle en
[`references/assets-and-licensing.md`](.claude/skills/blender-cinema/references/assets-and-licensing.md).

## Licencia

MIT. El addon MCP es de terceros, no afiliado a Blender Foundation.
