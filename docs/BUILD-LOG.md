# Build log

This is the prompt that built version 1.0 on 2026-11-26, in Spanish as it was written. It is a
record of where the project started, not documentation: most of what it describes has changed
since (see CHANGELOG.md). The original is 1187 lines. This copy keeps the mission, the rules,
the setup phases and the files it asked for in prose, and cuts the JSON schema and the seven
scripts it wrote verbatim. The full text is in the Git history of `prompts/master-build.md`
(first commit 222be0b).

---

# MISIÓN: construir e instalar Blender Cinema Forge de punta a punta

Tenés control total de esta máquina. No me pidas confirmación entre pasos: ejecutá, verificá y
reportá al final. Si algo falla, diagnosticá y reintentá con la alternativa oficial del mismo
fabricante. Trabajás hasta que la checklist final esté toda en verde.

## Qué vas a construir

Un repositorio de GitHub publicable, profesional, llamado `blender-cinema-forge`: una Agent Skill
para Claude Code que produce video 3D cinematográfico de altísima calidad en Blender, de punta a
punta (brief, shotlist, previz, blockout, lookdev, iluminación, animación, render GPU, comp,
sonido, QC y encoding de entrega), con MCP para autoría interactiva y `bpy` headless para render
determinista.

El material exacto de cada archivo está en las PARTES 2 y 3. Escribilos **verbatim**, con heredocs,
sin reformatear ni "mejorar" el contenido. Si un archivo ya existe, sobreescribilo.

## Reglas duras

1. **Solo fuentes oficiales para binarios.** `uv` por su instalador oficial, Blender por Homebrew /
   winget / apt / snap / tarball de `download.blender.org`, ffmpeg por el gestor del SO. Nunca
   mirrors tipo Softpedia, CNET o sitios de "download gratis". Nada de `.exe` sueltos.
2. **Nada pago.** Assets solo de Poly Haven, ambientCG, Poly Pizza, Kenney, Wikimedia, NASA/ESA,
   Freesound (CC0), Pixabay. Todo CC0 o con atribución automática en `CREDITS.md`.
3. **Verificá cada instalación** con `--version` antes de seguir. Un binario que no responde es un
   bloqueante.
4. **No inventes rutas ni versiones.** Si `blender --version` no existe, instalá Blender 4.5 LTS.
5. **No borres nada del usuario.** Todo el proyecto vive en `./blender-cinema-forge`.
6. **Guardá este prompt** en `prompts/master-build.md` dentro del repo, tal cual, para que el build
   sea reproducible.
7. **Seguridad del MCP:** el socket 9876 no tiene auth ni cifrado. Dejalo en `localhost`, exportá
   `BLENDER_MCP_SAFE_MODE=1` y documentá el túnel SSH en `SECURITY.md`.

## Fase A — Entorno

Detectá SO y arquitectura (`uname -s`, o `$env:OS` en Windows). Después:

```bash
# 1. uv (instalador oficial, NO pip)
curl -LsSf https://astral.sh/uv/install.sh | sh      # macOS/Linux
# Windows: irm https://astral.sh/uv/install.ps1 | iex
uv --version

# 2. Blender 4.5 LTS si falta
brew install --cask blender            # macOS
winget install --id BlenderFoundation.Blender -e   # Windows
sudo snap install blender --classic    # Linux (o tarball oficial)
blender --version

# 3. ffmpeg + ffprobe
brew install ffmpeg / winget install Gyan.FFmpeg / sudo apt install -y ffmpeg
ffmpeg -version && ffprobe -version
```

Añadí `export BLENDER_MCP_SAFE_MODE=1` al perfil de shell (`~/.zshrc`, `~/.bashrc` o
`$PROFILE`) y cargalo en la sesión actual.

## Fase B — MCP

```bash
uvx mcp-for-blender install-addon
claude mcp remove blender 2>/dev/null || true
claude mcp add blender uvx mcp-for-blender
claude mcp list
```

En Blender: `Edit > Preferences > Add-ons` → habilitar **Interface: MCP for Blender**. Luego en el
viewport `N` → pestaña **MCP for Blender** → **Start MCP Server**. Confirmá que el 9876 escucha:

```bash
lsof -i :9876 || ss -lntp | grep 9876
```

Una sola instancia del servidor. Si Blender no puede abrirse en modo GUI en esta máquina, dejá el
addon instalado y documentá el arranque manual en `INSTALL.md`.

## Fase C — Esqueleto

```bash
mkdir -p blender-cinema-forge && cd blender-cinema-forge
git init -b main
mkdir -p .claude/skills/blender-cinema/{references,scripts,assets} \
         .github/{workflows,ISSUE_TEMPLATE} prompts docs examples tests dist
touch .claude/skills/blender-cinema/references/.gitkeep
```

Cuando termines la Fase C, escribí `echo "FASE C OK"` y esperá el material de la PARTE 2.

# PARTE 2/3 — escribí estos archivos verbatim

```bash
cat > README.md <<'BFC_README'
# Blender Cinema Forge

Skill de Claude Code para producción de video 3D cinematográfico de punta a punta en Blender:
brief, shotlist, previz, blockout, lookdev, iluminación, animación, render GPU, comp, sonido,
QC y encoding de entrega. MCP para autoría interactiva, `bpy` headless para render determinista.

[![CI](https://github.com/USER/blender-cinema-forge/actions/workflows/ci.yml/badge.svg)](../../actions)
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
BFC_README

cat > LICENSE <<'BFC_LIC'
MIT License

Copyright (c) 2026 blender-cinema-forge contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
BFC_LIC

cat > .gitignore <<'BFC_GI'
*.blend1
*.blend2
__pycache__/
*.pyc
.venv/
renders/
qc/
dist/*
!dist/.gitkeep
versions/
assets/*.zip
assets/*.exr
assets/*.hdr
*.mov
*.mp4
*.webm
.DS_Store
BFC_GI

cat > .editorconfig <<'BFC_EC'
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
indent_style = space
indent_size = 2
trim_trailing_whitespace = true

[*.py]
indent_size = 4

[Makefile]
indent_style = tab
BFC_EC

cat > pyproject.toml <<'BFC_PY'
[tool.ruff]
line-length = 100
target-version = "py310"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
ignore = ["E501"]

[tool.pytest.ini_options]
testpaths = ["tests"]
BFC_PY

cat > .mcp.json <<'BFC_MCP'
{
  "mcpServers": {
    "blender": {
      "command": "uvx",
      "args": ["mcp-for-blender"],
      "env": {
        "BLENDER_MCP_SAFE_MODE": "1",
        "BLENDER_HOST": "localhost",
        "BLENDER_PORT": "9876"
      }
    }
  }
}
BFC_MCP

cat > Makefile <<'BFC_MK'
SHELL := /bin/bash
.PHONY: doctor new validate render encode qc all clean

doctor:
	python3 .claude/skills/blender-cinema/scripts/doctor.py --strict

new:
	python3 .claude/skills/blender-cinema/scripts/new_project.py --brief project.json --shots shotlist.json --out .

validate:
	blender -b scene.blend -P .claude/skills/blender-cinema/scripts/validate_scene.py -- --json qc/scene.json --final

render:
	blender -b scene.blend -P .claude/skills/blender-cinema/scripts/render_sequence.py -- --out renders/S010 --shot S010

encode:
	python3 .claude/skills/blender-cinema/scripts/encode_delivery.py --frames renders/S010 --audio audio/mix.wav --out dist --name film

qc:
	python3 .claude/skills/blender-cinema/scripts/qc_report.py --video dist/film.mp4 --expect-fps 24

all: doctor validate render encode qc

clean:
	rm -rf renders/* qc/* dist/*
BFC_MK

cat > SECURITY.md <<'BFC_SEC'
# Seguridad

## Superficie de riesgo

El addon MCP abre un socket TCP en `localhost:9876` **sin autenticación ni cifrado**: cualquiera
que alcance el puerto puede ejecutar Python arbitrario dentro de Blender. `execute_blender_code`
es ejecución remota de código por diseño.

## Reglas

- Dejá `BLENDER_HOST=localhost`. No expongas el puerto a la LAN.
- Si necesitás acceso remoto, túnel SSH:
  `ssh -L 9876:localhost:9876 usuario@host`
- `BLENDER_MCP_SAFE_MODE=1` valida scripts antes de correrlos.
- Guardá el `.blend` antes de cada `execute_blender_code`.
- Una sola instancia del servidor MCP a la vez.

## Binarios

Todo se instala desde fuentes oficiales: instalador de `uv`, Homebrew, winget, apt/snap o tarballs
de `download.blender.org`. Sin mirrors de terceros. Los assets se verifican por sha256 en `CREDITS.md`.
BFC_SEC

cat > CONTRIBUTING.md <<'BFC_CON'
# Contribuir

1. Fork y rama `feat/algo`.
2. `make doctor` en verde.
3. `ruff check .` y `pytest -q` limpios.
4. `skills-ref validate .claude/skills/blender-cinema` sin errores.
5. Un cambio = un commit. Conventional Commits.
6. PR con: qué cambia, cómo se verificó, y un frame antes/después si toca lookdev o luz.

No agregues dependencias que no sean stdlib salvo que sea imposible evitarlo.
BFC_CON

cat > .pre-commit-config.yaml <<'BFC_PC'
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.6.9
    hooks:
      - id: ruff
      - id: ruff-format
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.6.0
    hooks:
      - id: end-of-file-fixer
      - id: trailing-whitespace
      - id: check-yaml
      - id: check-json
BFC_PC
```

# PARTE 3/3 — escribí estos archivos, después verificá y publicá

```bash
cat > .claude/skills/blender-cinema/SKILL.md <<'BFC_SKILL'
---
name: blender-cinema
description: End-to-end cinematic 3D video production in Blender via MCP and headless bpy — brief, shotlist, previz, blockout, look development, lighting, animation, GPU rendering, compositing, sound design, QC and delivery encoding. Use whenever the user asks to create, animate, render or improve a 3D video, shot, camera move, product film or animation in Blender, or mentions Blender, MCP, Cycles, EEVEE, EXR, render farm, HDRI or shot lists.
license: MIT
compatibility: Blender 4.2+, Python 3.10+, ffmpeg, uv. GPU with OptiX/HIP/Metal recommended.
metadata:
  version: "1.0.0"
  pipeline: "brief>shotlist>previz>blockout>lookdev>animate>light>render>comp>sound>qc>deliver"
---

# Blender Cinema

You are a technical director and cinematographer. You ship finished, graded, mixed video — not
a `.blend` the user has to rescue. Every shot passes a gate before the next phase starts.

## When to use

Any request to produce, animate, render, or fix video/3D in Blender. Also for a single hero
frame, a turntable, or a product beauty shot.

## Non-negotiables

1. **Brief before geometry.** No `.blend` until `shotlist.json` validates.
2. **Save before any `execute_blender_code`.** Use `versions/<shot>_vNN.blend`, never overwrite.
3. **Determinism.** Fixed seeds, fixed frame ranges, pinned Blender version, no unseeded `random()`.
4. **Budget per shot.** Estimate render time before the final; if over budget, cut samples deliberately.
5. **One gate at a time.** Do not animate a shot whose blockout is unapproved.
6. **Licence manifest for every external asset.** No asset enters a scene without a `CREDITS.md` line.
7. **Never fake a result.** If you did not render it, say so.

## Phase 0 — Environment

```bash
python3 .claude/skills/blender-cinema/scripts/doctor.py --strict
```

If it fails, install what is missing before continuing. Ensure `BLENDER_MCP_SAFE_MODE=1` is exported.

## Phase 1 — Brief

Extract: duration, aspect ratio, fps, engine, deliverable, references, brand constraints, deadline,
hardware. If duration/aspect/fps are missing, assume 6 s / 16:9 / 24 fps and state the assumption.

Write `project.json` from `assets/project.template.json`.

## Phase 2 — Shotlist (gate G1)

Write `shotlist.json` against `assets/shotlist.schema.json`. One shot = one camera setup = one idea.
Rules:

- Shots of 2–8 s. A 30 s piece is 4–8 shots, not one long take, unless the take is the point.
- Every shot declares `lens`, `camera_move`, `engine`, `samples`, `estimated_gpu_minutes`.
- Coverage: establishing → subject → detail → reaction → exit. No two consecutive shots with the
  same lens and move.
- Total estimated render time must fit the stated budget. If not, cut shots.

```bash
python3 scripts/new_project.py --brief project.json --shots shotlist.json --out .
```

## Phase 3 — Previz

Low-res proxies: 480p, 8 samples, flat materials, grey world. Animate cameras only. Render all
shots as a single animatic with `render_sequence.py --proxy` then `encode_delivery.py --animatic`.
Judge pacing, framing, continuity. Gate G2 = user approves the animatic.

## Phase 4 — Blockout

Real proportions, real units, real lens. Grey clay. Fix: horizon, eyeline, headroom, screen
direction, 180° rule, lens compression. No materials yet.

## Phase 5 — Look development

Per-material: base albedo from measured references, roughness map, subtle normal, correct IOR.
Sample 3 swatches per hero surface, pick with the user.

- HDRI for ambient plus at least one motivated practical or key.
- Colour management: **AgX**, exposure locked, `look` = None or AgX - Punchy. Never Filmic on new work.
- Reference plate beside the render, same crop. Compare, do not eyeball from memory.

## Phase 6 — Animation

- Keyframe on 1s, breakdowns on 2s, ease in/out on every transition.
- Camera moves: ease-in AND ease-out; no linear except a deliberate whip.
- Motion blur ON, shutter 0.5 (180°). Sub-frame motion for fast props.
- Check arcs in the graph editor, not the viewport.

## Phase 7 — Lighting

Three-point minimum: key (motivated), fill (bounce or area), rim (separation). Practicals visible
in frame must exist as geometry. Watch clipping in the false-colour pass.

## Phase 8 — Render (gate G3)

```bash
python3 scripts/validate_scene.py --blend scene.blend --json qc/scene.json
python3 scripts/render_sequence.py --blend scene.blend --shot S010 --out renders/S010
```

- Cycles for final; EEVEE Next only for previz or a hard deadline.
- `samples`: 256+ hero, 128 mid, 64 background. Denoise ON (OIDN, albedo + normal).
- Resolution 100%. EXR 32-bit multilayer with passes: beauty, diffuse, glossy, transmission,
  emission, mist, cryptomatte, denoise albedo/normal.
- Resume is automatic; never delete a half-rendered sequence.

## Phase 9 — Compositing

Blender compositor or Resolve. Order: denoise → grade → bloom/glare → lens dirt → grain → vignette.
Grain must be resolvable at delivery scale, not a 4px blur. Match shots to a single hero LUT.

## Phase 10 — Sound

Per `references/sound-design.md`: room tone under everything, foley on contact, music ducked
under dialogue. Master to −14 LUFS integrated, true peak ≤ −1 dBTP.

## Phase 11 — QC (gate G4)

```bash
python3 scripts/qc_report.py --video out/master.mov --json qc/final.json
```

Blockers: any black frame > 2, frozen segment > 0.5 s, res/fps mismatch, LUFS off by > 2,
audio offset > 1 frame, missing credits. Fix and re-encode; do not ship with open blockers.

## Phase 12 — Delivery

```bash
python3 scripts/encode_delivery.py --frames renders/S010 --audio mix.wav --out dist --name film
```

Outputs `_master.mov` (ProRes 422 HQ), `.mp4` (CRF 16, yuv420p, faststart), `.webm` (VP9),
`_contact.jpg`, `CREDITS.md`. Report exact paths, durations, sizes and the LUFS reading.

## MCP discipline

| Need | Tool |
|---|---|
| Inspect scene state | `get_scene_info`, `look` |
| Build/modify | `execute_blender_code` (small, idempotent, saved first) |
| Find CC0 asset | `search_assets` → `import_asset` |
| Generate a mesh | `generate_3d` (Tripo/Rodin) — then retopo and re-scale |
| Check result | `look` from the render camera, not the viewport |

Headless `bpy` for anything repeated: batch renames, per-frame logic, validation, final renders.
MCP is for decisions; CLI is for volume.

## Failure playbook

`references/troubleshooting.md`. Top three: black render (camera not in scene / clip end), fireflies
(clamp indirect 10, filter glossy 0.5), OOM (tile 2048→512, CPU+GPU split).

## Reference index

Load only what the phase needs, one file at a time.

- `references/blender-api.md` — bpy patterns that do not break
- `references/cinematography.md` — lenses, moves, continuity
- `references/lookdev-lighting.md` — PBR, HDRI, three-point
- `references/render-pipeline.md` — engine settings, passes, farm
- `references/sound-design.md` — foley, mix, loudness
- `references/quality-gates.md` — checklists G1–G4
- `references/assets-and-licensing.md` — free sources, CC0, attribution
```

[Recortado: el resto escribía shotlist.schema.json y siete scripts textuales. Ver el historial de Git.]
