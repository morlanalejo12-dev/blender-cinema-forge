# Blender Cinema Forge

Renders de Blender listos para animar con imagen-a-video (Higgsfield o similar).

Render de origen para animar, no el video final:

![Render de origen: frasco de vidrio girando sobre un plato negro, Cycles](docs/media/demo.gif)

Una skill de Claude Code que arma la escena, renderiza placas de keyframe limpias (plate, clay, control), las
valida con perfiles y deja un pack listo para subir al modelo de imagen-a-video.

[![CI](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Blender](https://img.shields.io/badge/blender-4.2%2B%20%C2%B7%20probado%204.2%2C%204.5%2C%205.2-orange)](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/smoke-render.yml)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)](CONTRIBUTING.md)

## El problema

- Un modelo de imagen-a-video amplifica todo lo que trae la placa: grano, negros aplastados, bordes sucios.
- Pedirle "un render 3D" a un agente devuelve un `.blend` a medio hacer, sin criterio de terminado.
- Nadie verifica la placa antes de subirla: aspecto, niveles y aire para el movimiento se descubren tarde.

## Quickstart

```bash
uvx mcp-for-blender install-addon
claude mcp add blender uvx mcp-for-blender
cp -r .claude/skills/blender-cinema ~/.claude/skills/
bash .claude/skills/blender-cinema/scripts/selfcheck.sh
```

Después, en Claude Code: `/blender-cinema` y el brief. Ejemplo: *"6 s, dron orbital sobre un faro de 1920, niebla, atardecer"*.

## Qué incluye

| Pieza | Qué hace |
| --- | --- |
| `SKILL.md` | 12 fases con 4 gates; el entregable por defecto es una placa, no un film |
| `scripts/still.py` | Placas de keyframe: `plate` neutra, `clay` gris, `control` EXR; aspectos de video; par A/B |
| `scripts/plate_lint.py` | QC de placa con perfiles `plate`/`clay`/`packshot`: aspecto, niveles del centro, clipping, aire |
| `scripts/pack_shot.py` | Pack para subir: placa, prompt, preset, negativo, README |
| `presets/higgsfield_map.json` | Movimiento → preset de Higgsfield Camera Controls, 16 nombres verificados (2026-11-28) |
| `scripts/plan.py` | Lint del shotlist y presupuesto de render; exit 1 si algo no cierra |
| `scripts/render_sequence.py` | Render por frame, reanudable: PNG, DPX 10-bit con AgX horneado, EXR multicapa |
| `scripts/qc_report.py` | Frames negros, congelados, fps, LUFS |
| `scripts/validate_scene.py` | Cámara, rango, muestras, texturas perdidas, polígonos |
| `scripts/apply_preset.py` | Presets de cámara, luz y look; órbita con ease; `--subject/--fill` |
| `scripts/framing.py` | Distancia para un encuadre, FOV, dolly zoom, límite de paneo |
| `scripts/fetch_asset.py` | Poly Haven y ambientCG con sha256 en `CREDITS.md` |
| `scripts/selfcheck.sh` | Placa clay + lint + pack, y los tres caminos de color del film |
| `templates/` | Producto, paisaje, retrato y corredor sci-fi; tres con escena procedural (`scene.py`) |
| `presets/` · `cookbook/` | Rigs JSON y seis recetas con criterio de terminado |
| `scripts/encode_delivery.py` | Opcional, solo para film completo: MP4, WebM, master ProRes, contact sheet |

## Lo que no hace (todavía)

- No toca rigging, escultura, retopología, UV ni export a motor. Para eso usá un pack generalista como `cc-blender-skill`.
- Caras humanas desde primitivas salen abstractas: importá un modelo.
- Sin render farm: 4K en CPU tarda lo que tarda (el clip del demo, 720p, tardó 108 min).
- Probado en CI con Blender 4.2.22, 4.5.3 y 5.2.2; otras versiones no están probadas.
- La ruta EXR usa tonemap Hable, no AgX. Solo PNG y DPX llevan AgX real.
- Los presets son punto de partida, no resultados.
- Los looks (Punchy, etc.) en DPX se avisan, no se hornean.
- No hay control de versiones de assets ni colaboración multiusuario.

Detalle por versión y backend en [`COMPAT.md`](COMPAT.md). ¿Falta algo que necesitás? [Abrí un issue](https://github.com/morlanalejo12-dev/blender-cinema-forge/issues/new/choose).

## Galería

| Placa clay → placa neutra → resultado graduado | |
| --- | --- |
| ![Placa clay del frasco](gallery/plate_clay.jpg) | ![Placa neutra del frasco](gallery/plate_neutral.jpg) |
| ![Resultado graduado del frasco](gallery/product.jpg) | Las tres etapas del mismo frame: forma, placa para subir, look final |

| Establishing al atardecer | Corredor sci-fi |
| --- | --- |
| ![Faro sobre un acantilado al atardecer, sol bajo sobre el mar](gallery/landscape.jpg) | ![Pasillo octogonal con tiras de luz cian y puerta ámbar al fondo](gallery/corridor.jpg) |

Datos de cada render (preset, muestras, minutos) en [`gallery/`](gallery/README.md).

## Tutorial

[`TUTORIAL.md`](TUTORIAL.md): de cero a un MP4 con QC en verde, en 8 pasos con el comando exacto y qué deberías ver.

## Arquitectura

1. MCP decide (inspeccionar, mirar, cambios chicos); `bpy` headless ejecuta lo repetido y el render final.
2. Cada fase deja un artefacto en disco (`shotlist.json`, `qc/scene.json`, frames, `qc/final.json`).
3. Ningún gate se aprueba con una opinión: lo aprueba un script con exit code.
4. Color: AgX horneado en DPX 10-bit para el master; EXR multicapa solo para comp.
5. Compatibilidad 4.2 → 5.x por `hasattr`, nunca por versión asumida. Detalle en [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Créditos

Escenas y materiales procedurales. Assets externos solo CC0 (Poly Haven, ambientCG, Poly Pizza, Kenney) o
CC-BY con atribución automática en `CREDITS.md`. Ver [`assets-and-licensing.md`](.claude/skills/blender-cinema/references/assets-and-licensing.md).

## Licencia

MIT. El addon MCP (`mcp-for-blender`) es de terceros y no está afiliado a Blender Foundation.
