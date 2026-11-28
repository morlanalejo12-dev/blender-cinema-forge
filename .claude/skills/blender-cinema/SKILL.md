---
name: blender-cinema
description: Blender renders ready to animate with image-to-video (Higgsfield and similar) — keyframe plates, clay and control passes, upload packs — plus end-to-end cinematic production via MCP and headless bpy (brief, shotlist, previz, blockout, look development, lighting, animation, GPU rendering, compositing, sound design, QC, delivery). Use whenever the user asks to create, animate, render or improve a 3D video, shot, camera move, product film or animation in Blender, or mentions Blender, MCP, Cycles, EEVEE, EXR, render farm, HDRI or shot lists.
license: MIT
compatibility: Blender 4.2+, Python 3.10+, ffmpeg, uv. GPU with OptiX/HIP/Metal recommended.
metadata:
  version: "1.2.1"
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

## Backend

Two MCP backends exist (ahujasid, default; official Blender Lab, Blender 5.1+). Pick one at the
start and keep it for the whole task. Identify tools by **capability** (inspect scene, run code,
look at the result, import assets), never by a fixed name: the names differ per backend. Map and
real names in `references/mcp-backends.md`; `doctor.py` reports which backend it expects.

## Phase 0 — Environment

```bash
python3 .claude/skills/blender-cinema/scripts/doctor.py --strict
```

If it fails, install what is missing before continuing. Ensure `BLENDER_MCP_SAFE_MODE=1` is exported.

## Phase 1 — Brief

Extract: duration, aspect ratio, fps, engine, deliverable, references, brand constraints, deadline,
hardware. If duration/aspect/fps are missing, assume 6 s / 16:9 / 24 fps and state the assumption.

Write `project.json` from `assets/project.template.json`, or start from `templates/<name>/`.
Presets in `presets/` (camera, light, look): `scripts/apply_preset.py`.

## Phase 2 — Shotlist (gate G1)

Write `shotlist.json` against `assets/shotlist.schema.json`. One shot = one camera setup = one idea.
Rules:

- Shots of 2–8 s. A 30 s piece is 4–8 shots, not one long take, unless the take is the point.
- Every shot declares `lens`, `camera_move`, `engine`, `samples`, `estimated_gpu_minutes`.
- Coverage: establishing → subject → detail → reaction → exit. No two consecutive shots with the
  same lens and move.
- Total estimated render time must fit the stated budget. If not, cut shots.

```bash
python3 scripts/plan.py shotlist.json   # lint + budget, exit 1 on issues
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

Framing is solved, not eyeballed: `scripts/framing.py` and `references/forced-perspective.md`
(vertical sensor = width × res_y / res_x; `apply_preset.py --subject OBJ --fill 0.6`).

- HDRI for ambient plus at least one motivated practical or key.
- Colour management: **AgX**, exposure locked, `look` = None or AgX - Punchy. Never Filmic on new work.
- Reference plate beside the render, same crop. Compare, do not eyeball from memory.

## Phase 6 — Animation

- Keyframe on 1s, breakdowns on 2s, ease in/out on every transition.
- Camera moves: ease-in AND ease-out; no linear except a deliberate whip.
- Motion blur ON, shutter 0.5 (180°). Sub-frame motion for fast props.
- Check arcs in the graph editor, not the viewport.
- Speeds, holds and rigs per move: `references/camera-moves.md`. Pan/orbit ≤ HFOV/7 deg/s
  (5.66 at 50 mm); with ease the peak is 1.5× the average.

## Phase 7 — Lighting

Three-point minimum: key (motivated), fill (bounce or area), rim (separation). Practicals visible
in frame must exist as geometry. Watch clipping in the false-colour pass.

## Phase 8 — Keyframe plates (gate G3)

The default deliverable is a **plate**, not a graded film: a neutral keyframe an image-to-video model
will animate. No baked grain, vignette or bloom (the model amplifies them). Clay is first class.

```bash
blender -b scene.blend -P scripts/still.py -- --out packs/S010 --shot S010 --target plate --aspect 16:9
python3 scripts/plate_lint.py packs/S010/start_0001.png --profile plate|clay|packshot --move <move>
```

Targets `plate` / `clay` / `control`, aspects from a closed list, `--pair` for start/end, air for the
move. Full guide: `references/higgsfield.md`.

Only when the user asks for a finished film, render the sequence:

```bash
blender -b scene.blend -P scripts/validate_scene.py -- --json qc/scene.json --final
blender -b scene.blend -P scripts/render_sequence.py -- --shot S010 --out renders/S010
```

- Cycles for final; EEVEE Next only for previz or a hard deadline.
- `samples`: 256+ hero, 128 mid, 64 background. Denoise ON (OIDN, albedo + normal).
- Resolution 100%. Master: `--format dpx` (10-bit, AgX baked). Review: PNG 16-bit. For comp:
  `--format exr-multilayer` with passes: beauty, diffuse, glossy, transmission,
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
python3 scripts/qc_report.py --video dist/film.mp4 --expect-fps 24 --json qc/final.json
```

Blockers: any black frame > 2, frozen segment > 0.5 s, res/fps mismatch, LUFS off by > 2,
audio offset > 1 frame, missing credits. Fix and re-encode; do not ship with open blockers.

## Phase 12 — Delivery pack

```bash
python3 scripts/pack_shot.py --dir packs/S010 --move orbit --subject "..." --keep "shape, label, lighting"
```

Pack = plate(s), `prompt.txt`, `preset.txt`, `negative.txt`, `README.md`, `still.json`. Presets in
`presets/higgsfield_map.json` are suggestions until confirmed in the UI. Report the plate_lint result.

Only for a finished film (on request):

```bash
python3 scripts/encode_delivery.py --frames renders/S010 --audio mix.wav --out dist --name film
```

Outputs `_master.mov` (ProRes 422 HQ), `.mp4` (CRF 16, yuv420p, faststart), `.webm` (VP9),
`_contact.jpg`, `CREDITS.md`. Report exact paths, durations, sizes and the LUFS reading.

## MCP discipline

| Need | Tool |
| --- | --- |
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

Load only what the phase needs, one file at a time. Paths are relative to this skill folder.

- `references/blender-api.md` — bpy patterns that do not break
- `references/cinematography.md` — lenses, moves, continuity
- `references/lookdev-lighting.md` — PBR, HDRI, three-point
- `references/render-pipeline.md` — engine settings, passes, farm
- `references/sound-design.md` — foley, mix, loudness
- `references/quality-gates.md` — checklists G1–G4
- `references/assets-and-licensing.md` — free sources, CC0, attribution
- `references/troubleshooting.md` — symptom → cause → fix
- `references/camera-moves.md` — eleven moves: duration, speed, easing, rig, failure (Phase 6)
- `references/forced-perspective.md` — exaggeration, dolly zoom, FOV, vertical sensor (Phase 5)
- `references/mcp-backends.md` — ahujasid vs official Blender Lab, capabilities and names
- `references/higgsfield.md` — plates for image-to-video: targets, presets, prompt formula, failures
- `templates/<name>/` — brief, shotlist and procedural `scene.py` to start from
- `presets/` — camera, light and look JSON for `scripts/apply_preset.py`
- `cookbook/` — six recipes with a definition of done
