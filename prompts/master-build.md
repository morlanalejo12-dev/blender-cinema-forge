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
BFC_SKILL

cat > .claude/skills/blender-cinema/assets/shotlist.schema.json <<'BFC_SCH'
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "Shotlist",
  "type": "object",
  "required": ["project", "shots"],
  "properties": {
    "project": {
      "type": "object",
      "required": ["title", "duration_s", "aspect", "fps", "engine"],
      "properties": {
        "title": { "type": "string" },
        "duration_s": { "type": "number", "minimum": 1, "maximum": 600 },
        "aspect": { "enum": ["16:9", "9:16", "1:1", "4:5", "2.39:1", "21:9"] },
        "fps": { "enum": [23, 24, 25, 30, 48, 50, 60] },
        "engine": { "enum": ["CYCLES", "BLENDER_EEVEE_NEXT"] },
        "budget_gpu_minutes": { "type": "number" },
        "references": { "type": "array", "items": { "type": "string" } }
      }
    },
    "shots": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["id", "duration_frames", "lens", "camera_move", "engine", "samples", "description"],
        "properties": {
          "id": { "type": "string", "pattern": "^S[0-9]{3}$" },
          "duration_frames": { "type": "integer", "minimum": 24, "maximum": 240 },
          "lens": { "type": "number", "minimum": 8, "maximum": 300 },
          "camera_move": { "type": "string" },
          "engine": { "enum": ["CYCLES", "BLENDER_EEVEE_NEXT"] },
          "samples": { "type": "integer", "minimum": 16, "maximum": 4096 },
          "description": { "type": "string" },
          "dialogue": { "type": "string" },
          "assets": { "type": "array", "items": { "type": "string" } },
          "estimated_gpu_minutes": { "type": "number" },
          "notes": { "type": "string" }
        }
      }
    }
  }
}
BFC_SCH

cat > .claude/skills/blender-cinema/assets/project.template.json <<'BFC_PT'
{
  "title": "",
  "logline": "",
  "duration_s": 6,
  "aspect": "16:9",
  "fps": 24,
  "engine": "CYCLES",
  "budget_gpu_minutes": 60,
  "deliverable": "mp4",
  "references": [],
  "palette": [],
  "constraints": [],
  "hardware": { "gpu": "", "vram_gb": 0 }
}
BFC_PT

cat > .claude/skills/blender-cinema/assets/blender_scene_skeleton.py <<'BFC_SKEL'
"""Baseline cinematic scene. INSIDE Blender: blender -b -P this.py -- --out scene.blend"""
from __future__ import annotations
import argparse, sys

import bpy


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def main():
    a = parse()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    sc.cycles.samples = 256
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.cycles.transmission_bounces = 8
    sc.cycles.sample_clamp_indirect = 10.0
    sc.cycles.blur_glossy = 0.5
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    sc.render.fps = 24
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.film_transparent = False

    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0

    sc.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    sc.render.image_settings.color_depth = "16"
    for p in ("use_pass_diffuse", "use_pass_glossy", "use_pass_transmission",
              "use_pass_emit", "use_pass_mist", "use_pass_cryptomatte_object"):
        setattr(sc.view_layers[0], p, True)

    for name in ("CHARS", "PROPS", "ENV", "FX", "LIGHTS", "CAMS"):
        col = bpy.data.collections.new(name)
        sc.collection.children.link(col)

    cam_data = bpy.data.cameras.new("CAM_hero")
    cam_data.lens = 35
    cam_data.sensor_width = 36
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 2.8
    cam = bpy.data.objects.new("CAM_hero", cam_data)
    bpy.data.collections["CAMS"].objects.link(cam)
    cam.location = (6.0, -6.0, 2.2)
    sc.camera = cam

    world = bpy.data.worlds.new("WLD")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    sc.world = world

    sc.frame_start, sc.frame_end = 1, 144
    bpy.ops.wm.save_as_mainfile(filepath=a.out)
    print("saved", a.out)


main()
BFC_SKEL
```

Ahora los scripts. Son siete y van con `chmod +x` al final:

```bash
cat > .claude/skills/blender-cinema/scripts/doctor.py <<'BFC_DOC'
#!/usr/bin/env python3
"""Preflight: verifies the full toolchain. Exit 1 on any blocker with --strict."""
from __future__ import annotations
import argparse, json, os, platform, shutil, socket, subprocess, sys

MIN_BLENDER = (4, 2, 0)
MIN_DISK_GB = 20


def run(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as e:  # noqa: BLE001
        return 1, str(e)


def check_blender():
    exe = shutil.which("blender")
    if not exe:
        return "BLOCKER", "blender not on PATH"
    rc, out = run([exe, "--version"])
    if rc != 0:
        return "BLOCKER", f"blender --version failed: {out[:200]}"
    line = out.splitlines()[0] if out else ""
    nums = [int(n) for n in "".join(c if c.isdigit() else " " for c in line).split()][:3]
    if len(nums) >= 2 and tuple(nums[:2]) < MIN_BLENDER[:2]:
        return "BLOCKER", f"Blender {nums} < {MIN_BLENDER}"
    return "OK", line.strip()


def check_bin(name):
    exe = shutil.which(name)
    return ("OK", exe) if exe else ("BLOCKER", f"{name} not on PATH")


def check_port(port=9876):
    with socket.socket() as s:
        s.settimeout(1.5)
        if s.connect_ex(("127.0.0.1", port)) == 0:
            return "OK", f"listening on {port}"
    return "WARN", f"nothing on {port} — start the addon server in Blender"


def check_disk(path="."):
    free = shutil.disk_usage(path).free / 1e9
    return ("OK", f"{free:.1f} GB free") if free >= MIN_DISK_GB else ("WARN", f"only {free:.1f} GB free")


def check_uv():
    exe = shutil.which("uv")
    if not exe:
        return "BLOCKER", "uv missing (use the official installer)"
    rc, out = run([exe, "--version"])
    return ("OK", out.strip()) if rc == 0 else ("BLOCKER", "uv broken")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()

    results = {
        "os": (sys.platform, platform.platform()),
        "python": (sys.executable, platform.python_version()),
        "blender": check_blender(),
        "ffmpeg": check_bin("ffmpeg"),
        "ffprobe": check_bin("ffprobe"),
        "uv": check_uv(),
        "mcp_port": check_port(),
        "disk": check_disk(),
    }
    blockers = [k for k, v in results.items() if v[0] == "BLOCKER"]
    for k, (state, detail) in results.items():
        print(f"[{state:7}] {k}: {detail}")
    if a.json:
        with open(a.json, "w") as f:
            json.dump({k: {"state": v[0], "detail": v[1]} for k, v in results.items()}, f, indent=2)
    warns = sum(1 for v in results.values() if v[0] == "WARN")
    print(f"\n{len(blockers)} blocker(s), {warns} warning(s)")
    sys.exit(1 if (blockers and a.strict) else 0)


if __name__ == "__main__":
    main()
BFC_DOC

cat > .claude/skills/blender-cinema/scripts/validate_scene.py <<'BFC_VAL'
#!/usr/bin/env python3
"""Scene validator. Runs INSIDE Blender.

blender -b scene.blend -P validate_scene.py -- --json qc/scene.json --budget-m 500000
"""
from __future__ import annotations
import argparse, json, math, os, sys

import bmesh
import bpy

FINDINGS: list[dict] = []
POLY_BUDGET = 2_000_000


def add(sev: str, code: str, msg: str, obj: str | None = None):
    FINDINGS.append({"severity": sev, "code": code, "message": msg, "object": obj})


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--budget-m", type=int, default=POLY_BUDGET)
    ap.add_argument("--final", action="store_true")
    return ap.parse_args(argv)


def check_scene(scene, args):
    if not scene.camera:
        add("BLOCKER", "no_camera", "Scene has no active camera")
    if scene.frame_end <= scene.frame_start:
        add("BLOCKER", "frame_range", f"Invalid range {scene.frame_start}-{scene.frame_end}")
    if scene.render.resolution_percentage != 100:
        add("BLOCKER", "resolution_pct", f"resolution_percentage = {scene.render.resolution_percentage}")
    if scene.render.fps not in (23, 24, 25, 30, 48, 50, 60):
        add("WARN", "fps", f"Unusual fps {scene.render.fps}")
    if scene.render.engine == "CYCLES":
        if args.final and scene.cycles.samples < 64:
            add("BLOCKER", "samples", f"cycles.samples={scene.cycles.samples} for a final render")
        if args.final and not scene.cycles.use_denoising:
            add("WARN", "denoise", "Denoising disabled on a final render")
        if scene.cycles.device != "GPU":
            add("WARN", "cpu_render", "Cycles on CPU; final render will be slow")
        if scene.cycles.max_bounces > 16:
            add("WARN", "bounces", f"max_bounces={scene.cycles.max_bounces} is expensive")
    if scene.render.engine == "BLENDER_EEVEE_NEXT" and args.final:
        if scene.eevee.taa_render_samples < 64:
            add("WARN", "eevee_samples", "Low EEVEE samples for a final")
    vt = scene.view_settings.view_transform
    if vt not in ("AgX", "Filmic", "Standard"):
        add("WARN", "color_mgmt", f"view_transform={vt}")
    if scene.render.use_motion_blur and not 0.2 <= scene.render.motion_blur_shutter <= 1.0:
        add("WARN", "shutter", f"motion_blur_shutter={scene.render.motion_blur_shutter}")
    if not scene.render.filepath:
        add("WARN", "filepath", "Empty output filepath")


def check_data(budget):
    total = 0
    seen = {}
    for img in bpy.data.images:
        if img.source == "FILE" and not img.packed_file:
            if not os.path.exists(bpy.path.abspath(img.filepath)):
                add("BLOCKER", "missing_texture", img.filepath, img.name)
    for lib in bpy.data.libraries:
        if not os.path.exists(bpy.path.abspath(lib.filepath)):
            add("BLOCKER", "missing_lib", lib.filepath)
    for ob in bpy.context.view_layer.objects:
        base = ob.name.split(".")[0]
        if base in seen:
            add("WARN", "dup_name", f"Duplicate base name with {seen[base]}", ob.name)
        seen.setdefault(base, ob.name)
        if ob.type != "MESH":
            continue
        total += len(ob.data.polygons)
        if any(not math.isfinite(v) for row in ob.matrix_world for v in row):
            add("BLOCKER", "nan_transform", "Non-finite transform", ob.name)
        if ob.hide_render:
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        boundary = [e for e in bm.edges if not e.is_manifold]
        if boundary:
            add("WARN", "non_manifold", f"{len(boundary)} non-manifold edges", ob.name)
        bm.free()
        if not ob.data.uv_layers and any(m and m.use_nodes for m in ob.data.materials):
            add("WARN", "no_uv", "Textured material without UVs", ob.name)
    if total > budget:
        add("BLOCKER", "poly_budget", f"{total} polys over budget {budget}")
    else:
        add("OK", "poly_budget", f"{total} polys")


def main():
    args = parse()
    check_scene(bpy.context.scene, args)
    check_data(args.budget_m)
    blockers = [f for f in FINDINGS if f["severity"] == "BLOCKER"]
    report = {"blend": bpy.data.filepath, "blockers": len(blockers), "findings": FINDINGS}
    for f in FINDINGS:
        print(f"[{f['severity']:7}] {f['code']}: {f['message']} {f.get('object') or ''}")
    if args.json:
        os.makedirs(os.path.dirname(args.json) or ".", exist_ok=True)
        with open(args.json, "w") as fh:
            json.dump(report, fh, indent=2)
    print(f"\n{len(blockers)} blocker(s)")
    sys.exit(1 if blockers else 0)


main()
BFC_VAL

cat > .claude/skills/blender-cinema/scripts/render_sequence.py <<'BFC_REN'
#!/usr/bin/env python3
"""Resumable per-frame renderer. INSIDE Blender.

blender -b scene.blend -P render_sequence.py -- --out renders/S010 --shot S010 [--proxy]
"""
from __future__ import annotations
import argparse, os, sys, time

import bpy


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--shot", required=True)
    ap.add_argument("--start", type=int)
    ap.add_argument("--end", type=int)
    ap.add_argument("--proxy", action="store_true")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--force", action="store_true")
    return ap.parse_args(argv)


def main():
    a = parse()
    sc = bpy.context.scene
    start = a.start if a.start is not None else sc.frame_start
    end = a.end if a.end is not None else sc.frame_end
    os.makedirs(a.out, exist_ok=True)

    sc.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    sc.render.image_settings.color_depth = "16"
    sc.render.use_overwrite = True
    sc.render.use_placeholder = True
    if a.proxy:
        sc.render.resolution_percentage = 33
        sc.render.image_settings.file_format = "PNG"
        if sc.render.engine == "CYCLES":
            sc.cycles.samples = min(sc.cycles.samples, 16)
            sc.cycles.use_denoising = False
        sc.render.use_motion_blur = False

    todo = list(range(start, end + 1, a.step))
    t0 = time.time()
    done = 0
    for f in todo:
        ext = "png" if a.proxy else "exr"
        path = os.path.join(a.out, f"{a.shot}_{f:04d}.{ext}")
        if os.path.exists(path) and os.path.getsize(path) > 1024 and not a.force:
            print(f"skip {f}")
            continue
        sc.frame_set(f)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        done += 1
        elapsed = time.time() - t0
        rate = elapsed / done
        eta = rate * (len(todo) - done)
        print(f"frame {f} ok  avg {rate:.1f}s  eta {eta/60:.1f}min", flush=True)

    print(f"finished {done}/{len(todo)} in {(time.time()-t0)/60:.1f}min")


main()
BFC_REN

cat > .claude/skills/blender-cinema/scripts/encode_delivery.py <<'BFC_ENC'
#!/usr/bin/env python3
"""Encode rendered frames into delivery masters + contact sheet."""
from __future__ import annotations
import argparse, glob, json, os, shutil, subprocess, sys

PATTERNS = ("*.exr", "*.png", "*.jpg", "*.tif")
PRORES_PROFILE = "3"  # 422 HQ


def frames(d: str) -> list[str]:
    out: list[str] = []
    for p in PATTERNS:
        out += glob.glob(os.path.join(d, p))
    return sorted(out)


def probe(path: str) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", path],
                       capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[:400])
    return json.loads(p.stdout)


def build_cmd(frames_dir: str, out: str, fps: int, audio: str | None, kind: str) -> list[str]:
    src = ["-framerate", str(fps), "-start_number", "1", "-i", os.path.join(frames_dir, "S%04d.exr")]
    cmd = ["ffmpeg", "-y", "-hide_banner", *src]
    if audio:
        cmd += ["-i", audio]
    if kind == "master":
        cmd += ["-c:v", "prores_ks", "-profile:v", PRORES_PROFILE, "-pix_fmt", "yuv422p10le",
                "-vendor", "apl0", "-color_primaries", "bt709", "-color_trc", "bt709"]
    elif kind == "h264":
        cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                "-profile:v", "high", "-tune", "film", "-movflags", "+faststart"]
    elif kind == "webm":
        cmd += ["-c:v", "libvpx-vp9", "-crf", "28", "-b:v", "0", "-row-mt", "1", "-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "320k", "-ar", "48000"] if audio else ["-an"]
    cmd += [out]
    return cmd


def contact_sheet(frames_dir: str, out: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-i",
                    os.path.join(frames_dir, "S%04d.exr"), "-vf",
                    "fps=1/2,scale=480:-1,tile=4x4:padding=8:color=black",
                    "-frames:v", "1", out], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--audio")
    ap.add_argument("--animatic", action="store_true")
    a = ap.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found")
    os.makedirs(a.out, exist_ok=True)
    if not frames(a.frames):
        sys.exit(f"no frames in {a.frames}")

    jobs = [("h264", f"{a.name}.mp4")]
    if not a.animatic:
        jobs = [("master", f"{a.name}_master.mov"), ("h264", f"{a.name}.mp4"), ("webm", f"{a.name}.webm")]

    for kind, fname in jobs:
        target = os.path.join(a.out, fname)
        subprocess.run(build_cmd(a.frames, target, a.fps, a.audio, kind), check=True)
        print("wrote", target)

    if not a.animatic:
        contact_sheet(a.frames, os.path.join(a.out, f"{a.name}_contact.jpg"))
        print("wrote contact sheet")


if __name__ == "__main__":
    main()
BFC_ENC

cat > .claude/skills/blender-cinema/scripts/qc_report.py <<'BFC_QC'
#!/usr/bin/env python3
"""Delivery QC: black frames, freezes, loudness, stream spec. Exit 1 on blockers."""
from __future__ import annotations
import argparse, json, re, subprocess, sys

TARGET_LUFS = -14.0
LUFS_TOL = 2.0


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return (p.stdout or "") + (p.stderr or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--json")
    ap.add_argument("--expect-fps", type=float)
    a = ap.parse_args()

    findings, blockers = [], 0
    raw = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", a.video])
    info = json.loads(raw or "{}")
    v = next((s for s in info.get("streams", []) if s["codec_type"] == "video"), None)
    aud = next((s for s in info.get("streams", []) if s["codec_type"] == "audio"), None)
    if not v:
        findings.append({"severity": "BLOCKER", "code": "no_video", "message": "no video stream"})
        blockers += 1
    else:
        if a.expect_fps:
            num = float(v.get("r_frame_rate", "0/1").split("/")[0])
            if abs(num - a.expect_fps) > 0.5:
                findings.append({"severity": "BLOCKER", "code": "fps", "message": v.get("r_frame_rate")})
                blockers += 1
        if v.get("pix_fmt") not in ("yuv420p", "yuv422p10le", "yuv444p"):
            findings.append({"severity": "WARN", "code": "pix_fmt", "message": v.get("pix_fmt")})

    black = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", run(
        ["ffmpeg", "-hide_banner", "-i", a.video, "-vf", "blackdetect=d=0.1:pix_th=0.10", "-an", "-f", "null", "-"]))
    if len(black) > 2:
        findings.append({"severity": "BLOCKER", "code": "black_frames", "message": f"{len(black)} black segments"})
        blockers += 1
    freeze = re.findall(r"freeze_duration: ([\d.]+)", run(
        ["ffmpeg", "-hide_banner", "-i", a.video, "-vf", "freezedetect=n=0.003:d=0.5", "-an", "-f", "null", "-"]))
    if freeze:
        findings.append({"severity": "WARN", "code": "frozen", "message": f"{len(freeze)} freezes"})

    if aud:
        out = run(["ffmpeg", "-hide_banner", "-i", a.video, "-af", "ebur128=peak=true", "-f", "null", "-"])
        m = re.findall(r"I:\s*(-?[\d.]+) LUFS", out)
        if m:
            lufs = float(m[-1])
            sev = "OK" if abs(lufs - TARGET_LUFS) <= LUFS_TOL else "BLOCKER"
            findings.append({"severity": sev, "code": "loudness", "message": f"{lufs} LUFS"})
            blockers += sev == "BLOCKER"
    else:
        findings.append({"severity": "WARN", "code": "no_audio", "message": "no audio stream"})

    for f in findings:
        print(f"[{f['severity']:7}] {f['code']}: {f['message']}")
    if a.json:
        with open(a.json, "w") as fh:
            json.dump({"video": a.video, "blockers": blockers, "findings": findings}, fh, indent=2)
    print(f"\n{blockers} blocker(s)")
    sys.exit(1 if blockers else 0)


if __name__ == "__main__":
    main()
BFC_QC

cat > .claude/skills/blender-cinema/scripts/fetch_asset.py <<'BFC_FETCH'
#!/usr/bin/env python3
"""Download CC0 assets from Poly Haven / ambientCG with integrity check and manifest."""
from __future__ import annotations
import argparse, hashlib, json, os, sys, urllib.parse, urllib.request

UA = {"User-Agent": "blender-cinema-forge/1.0 (CC0 asset fetcher)"}


def get_json(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def download(url: str, dest: str) -> str:
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    h = hashlib.sha256()
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        while chunk := r.read(1 << 20):
            h.update(chunk)
            f.write(chunk)
    return h.hexdigest()


def polyhaven(kind: str, query: str, limit: int):
    assets = get_json("https://api.polyhaven.com/assets?" + urllib.parse.urlencode({"t": kind}))
    for k, v in [(k, v) for k, v in assets.items() if query.lower() in k.lower()][:limit]:
        print(f"{k}  {v.get('name')}  categories={v.get('categories')}")


def ambientcg(query: str, limit: int):
    q = urllib.parse.urlencode({"type": "Material", "limit": limit, "q": query, "include": "downloadData"})
    for a in get_json(f"https://ambientcg.com/api/v2/full_json?{q}").get("foundAssets", [])[:limit]:
        print(f"{a['assetId']}  {a.get('displayName')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["polyhaven", "ambientcg"], required=True)
    ap.add_argument("--type", default="hdris", help="polyhaven: hdris|textures|models")
    ap.add_argument("--query", required=True)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--id")
    ap.add_argument("--resolution", default="2k")
    ap.add_argument("--out", default="assets")
    ap.add_argument("--search-only", action="store_true")
    a = ap.parse_args()

    if a.search_only or not a.id:
        if a.source == "polyhaven":
            return polyhaven(a.type, a.query, a.limit)
        return ambientcg(a.query, a.limit)

    if a.source == "polyhaven":
        entry = get_json(f"https://api.polyhaven.com/files/{a.id}").get(a.type, {})
        pick = entry.get(a.resolution) or entry.get("1k") or next(iter(entry.values()), {})
        url = (pick.get("blend") or pick.get("gltf") or pick.get("hdri") or {}).get("url")
    else:
        url = f"https://ambientcg.com/get?file={a.id}_{a.resolution.upper()}-JPG.zip"
    if not url:
        sys.exit(f"no downloadable file for {a.id}")

    dest = os.path.join(a.out, os.path.basename(url))
    sha = download(url, dest)
    with open(os.path.join(a.out, "CREDITS.md"), "a") as f:
        f.write(f"- `{os.path.basename(dest)}` — {a.id} — {a.source} — CC0 — sha256:{sha[:16]}\n")
    print(f"saved {dest}\nsha256 {sha}")


if __name__ == "__main__":
    main()
BFC_FETCH

cat > .claude/skills/blender-cinema/scripts/new_project.py <<'BFC_NEW'
#!/usr/bin/env python3
"""Scaffold a production folder and validate the shotlist."""
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
DIRS = ["shots", "renders", "qc", "audio", "assets", "versions", "dist"]


def validate(shotlist: dict) -> list[str]:
    errs = []
    for key in ("project", "shots"):
        if key not in shotlist:
            errs.append(f"missing '{key}'")
    for s in shotlist.get("shots", []):
        for key in ("id", "duration_frames", "lens", "camera_move", "engine"):
            if key not in s:
                errs.append(f"shot {s.get('id', '?')}: missing '{key}'")
        if s.get("duration_frames", 0) > 240:
            errs.append(f"shot {s.get('id')}: over 10s, split it")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brief", required=True)
    ap.add_argument("--shots")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    brief = json.load(open(a.brief)) if os.path.exists(a.brief) else {}
    shots = json.load(open(a.shots)) if a.shots and os.path.exists(a.shots) else {"shots": []}
    errs = validate(shots) if shots.get("shots") else []
    if errs:
        print("\n".join(errs))
        sys.exit(1)

    os.makedirs(a.out, exist_ok=True)
    for d in DIRS:
        os.makedirs(os.path.join(a.out, d), exist_ok=True)
    json.dump(brief, open(os.path.join(a.out, "project.json"), "w"), indent=2)
    json.dump(shots, open(os.path.join(a.out, "shotlist.json"), "w"), indent=2)

    if shutil.which("blender"):
        subprocess.run(["blender", "-b", "--factory-startup", "-P",
                        os.path.join(SKILL, "assets", "blender_scene_skeleton.py"),
                        "--", "--out", os.path.join(a.out, "scene.blend")], check=False)
    print(f"project ready at {a.out}")


if __name__ == "__main__":
    main()
BFC_NEW

chmod +x .claude/skills/blender-cinema/scripts/*.py
```
