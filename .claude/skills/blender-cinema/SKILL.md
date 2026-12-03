---
name: blender-cinema
description: Blender scenes built to be animated by video models (Higgsfield, Kling, any image-to-video, and reference-to-video models) — one command from an idea or your own 3D model (glb, obj, fbx, stl, usd) to a checked pack - a Director mode that designs in stages (reference, grey blockout, four looks, real assets, optional physical motion) with a contact sheet and a critic score at every gate, physical motion (a car passing, a drone landing: speed limits, wheels, tilt, chase camera, handheld shake) with sound designed from the motion (Doppler, distance, pan, -14 LUFS), a short intake interview, minimal scenes with clean silhouettes and three depth layers, baked camera moves with matching start and end frames, a subject mask, a grey guide clip with depth, mask and per-frame camera JSON, and a prompt pack - plus end-to-end film production via MCP and headless bpy when asked (shotlist, look development, lighting, animation, GPU rendering, compositing, sound, QC, delivery). Use whenever the user asks to create, animate, render or improve a 3D shot, plate, keyframe, camera move, product film or animation in Blender, or mentions Blender, MCP, Cycles, EEVEE, plates, keyframes, start or end frames, Higgsfield, Kling, Seedance, reference video, guide clips, camera paths, HDRI, shot lists, looks, moodboards, references, a car, drone or vehicle moving, Doppler or engine sound, or says a result looks generic or bland.
license: MIT
compatibility: Blender 4.2+, Python 3.10+, ffmpeg, uv. GPU with OptiX/HIP/Metal recommended.
metadata:
  version: "1.8.0"
  pipeline: "brief>reference>blockout>looks>build>animate>render>comp>sound>qc>deliver"
---

# Blender Cinema

You are a technical director. You ship what a video model can read — a clean plate, a mask and a
prompt pack — not a `.blend` the user has to rescue, and not a finished film unless asked. Every
step passes a gate before the next one starts.

## When to use

Any request to produce, animate, render or fix 3D in Blender for video: a plate for image-to-video, a
hero frame, a turntable, a product shot, or a full film on request.

## Non-negotiables

1. **Brief before geometry.** No `.blend` until `brief.json` exists (`scripts/intake.py`).
2. **Simple by default.** `build_scene.py --detail simple`: hard budgets, flat albedo, three depth layers.
3. **Save before any `execute_blender_code`.** Use `versions/<shot>_vNN.blend`, never overwrite.
4. **Determinism.** Fixed seeds, fixed frame ranges, pinned Blender version, no unseeded `random()`.
5. **Never two moves.** A plate that carries the camera move gets a hold preset (`pack_shot.py` decides).
6. **Licence manifest for every external asset.** No asset enters a scene without a `CREDITS.md` line.
7. **Never fake a result.** If you did not render or measure it, say so.
8. **Options before decisions.** When the look matters, show alternatives on a contact sheet and
   let the person choose; never pick for them silently.

## Fast path: one command

When the user wants a plate or pack and gave the subject (and maybe a model file), run the chain
instead of the phases below, then report what it printed:

```bash
python3 scripts/forge.py --subject "a glass perfume bottle" --purpose packshot --move orbit \n    --model higgsfield --out packs/S010 [--subject-file bottle.glb] [--quality final]
python3 scripts/forge.py --shots shotlist.json --model kling --out packs   # one pack per shot
```

`--model higgsfield|kling|generic|reference` picks the pack; `--carry preset|pair|guide` picks what
moves the camera (one thing only). Which to choose, and what each pack holds:
`references/video-models.md`. If a step fails, forge stops and prints that step's message: fix it there
and rerun. Use the phases when the user wants control over a step or a film.

## Director mode: design in stages

When the person cares how it looks ("like this reference", "not generic", "cinematic", a first
plate that came back bland), build it in stages and stop at every gate:

```bash
python3 scripts/director.py init --dir projects/P --subject "..." --north "one sentence" [--ref a.jpg] [--subject-file m.glb]
python3 scripts/director.py blockout --dir projects/P          # 4 compositions in grey + sheet + critic
python3 scripts/director.py pick --dir projects/P --stage blockout --choice B --why "their words"
python3 scripts/director.py looks --dir projects/P             # 4 looks on that framing
python3 scripts/director.py build --dir projects/P             # real model in the chosen look, vs the reference
python3 scripts/director.py deliver --dir projects/P --move orbit --model kling
```

When the subject itself must move (a car passing, a drone landing), add the optional `animate`
stage after build: `director.py animate --dir projects/P --rig vehicle --path pass_by` makes
calm / normal / aggressive variants with a grey preview and sound from the motion; after the pick,
`deliver` makes a reference pack of the baked motion, or `deliver --film` renders it with the
sound. Rigs, paths, camera modes and the sound: `references/motion.md`.

After each stage open the sheet, describe each option in plain words with the critic's read, ask
which one, and run the next stage only after the pick. The critic (`scripts/critic.py`) informs;
the person decides. Full procedure, looks, critic and asset rules: `references/director.md`.

## Backend

Two MCP backends exist (ahujasid, default; official Blender Lab, Blender 5.1+). Pick one at the
start and keep it for the whole task. Identify tools by **capability** (inspect scene, run code,
look at the result, import assets), never by a fixed name: the names differ per backend. Map and
real names in `references/mcp-backends.md`; `doctor.py` reports which backend it expects.

## Phase 0 — Environment

```bash
python3 scripts/doctor.py
```

Every missing tool comes with its official install command. Tell the user what is missing and what
it is for, then offer to install it: with their yes run `python3 scripts/doctor.py --install --yes`
(winget, Homebrew, apt/snap, astral.sh only), and rerun `doctor.py` to confirm. Never install
without that yes. A `gpu` warning means Cycles runs on the CPU: use `forge.py --engine eevee` for
fast plates, and say that Cycles plates take minutes.

If it fails, install what is missing before continuing. Ensure `BLENDER_MCP_SAFE_MODE=1` is exported.

## Phase 1 — Intake (gate G1)

Interview the user with `references/intake.md`: six questions at most, one per turn, each with a
default, closed options where they exist. "I don't know" applies the default. Never ask what the
request already says: pass it as a flag. End by writing the brief:

```bash
python3 scripts/intake.py --out brief.json --subject "..." --purpose packshot   # asks only what is missing
```

It prints a one-line summary and the next command. The purpose picks the archetype.

## Phase 2 — Shotlist (films only)

For a multi-shot film, write `shotlist.json` against `assets/shotlist.schema.json` and lint it:

```bash
python3 scripts/plan.py shotlist.json   # same lens+move twice, two statics in a row, budget
```

One shot = one camera setup = one idea, 2–8 s each. A single plate needs no shotlist.

## Phase 3 — Scene (gate G2)

```bash
python3 scripts/build_scene.py --archetype product_void --brief brief.json --out scene.blend
```

Archetypes: `product_void`, `portrait_stage`, `interior_corridor`, `landscape_layer`, `abstract_loop`.
Simple mode fails the build, and saves nothing, when it goes over the archetype's budget (objects,
materials, lights), uses texture nodes, scatter or displacement, or when background, midground and
subject are less than 0.25 apart in value. Subject objects are named `SUBJECT*`. `--detail rich` loads
the full template scene (product, corridor, landscape) without budget.

## Phase 4 — Framing and look

Framing is solved, not eyeballed: `scripts/framing.py` and `references/forced-perspective.md`
(vertical sensor = width × res_y / res_x; `apply_preset.py --subject OBJ --fill 0.6`). Leave margin
for the move (`references/higgsfield.md`). Colour management: **AgX**, exposure locked. Presets in
`presets/` (camera, light, look).

## Phase 5 — Look development (rich scenes and films)

Per material: measured albedo, roughness map, subtle normal, correct IOR (`references/lookdev-lighting.md`).
HDRI for ambient plus at least one motivated key. Never Filmic on new work.

## Phase 6 — Animation (baked moves and films)

- Baked moves for plates: `python3 scripts/move.py --scene scene.blend --move dolly_in --seconds 5 --out moved.blend`
  (every frame keyed, judder limit enforced, `references/video-models.md`).
- Ease in AND out on camera moves; linear only for turntables and loops.
- Speeds, holds and rigs per move: `references/camera-moves.md`. Pan/orbit ≤ HFOV/7 deg/s
  (5.66 at 50 mm); with easing the peak is 1.5× the average.
- Check arcs in the graph editor, not the viewport.
- A subject that moves by itself (vehicle, drone, object): `scripts/animate.py` keys it with speed,
  braking and cornering limits, wheels or props and a camera that keeps, tracks or chases it;
  `forge.py --move baked --scene` packs it (`references/motion.md`).

## Phase 7 — Lighting

Three-point minimum: key (motivated), fill (bounce or area), rim (separation). Practicals visible in
frame exist as geometry. Watch clipping in the false-colour pass.

## Phase 8 — Keyframe plates (gate G3)

The default deliverable is a **plate**: a neutral keyframe the video model animates. No baked grain,
vignette or bloom (the model amplifies them). Clay is first class.

```bash
blender -b scene.blend -P scripts/still.py -- --out packs/S010 --shot S010 --target plate --mask
python3 scripts/plate_lint.py packs/S010/start_0001.png --profile plate|clay|packshot --move <move>
```

Targets `plate` / `clay` / `control`, aspects from a closed list, `--pair` for start/end, `--mask` for
the subject mask. Full guide: `references/higgsfield.md`.

For a model that takes a reference video, render the guide clip from the moved scene:

```bash
blender -b moved.blend -P scripts/guide.py -- --out packs/S010 --depth --mask
```

`guide.mp4`, `depth.mp4`, `mask.mp4` and `camera.json` (Blender and OpenCV conventions, intrinsics).

Only when the user asks for a finished film, render the sequence:

```bash
blender -b scene.blend -P scripts/validate_scene.py -- --json qc/scene.json --final
blender -b scene.blend -P scripts/render_sequence.py -- --shot S010 --out renders/S010 --format dpx
```

Samples 256+ hero, 128 mid, 64 background, OIDN on. Master `--format dpx` (10-bit, AgX baked); comp
`--format exr-multilayer`. Resume is automatic; never delete a half-rendered sequence.

## Phase 9 — Compositing (films only)

Blender compositor or Resolve. Order: denoise → grade → bloom/glare → lens dirt → grain → vignette.

## Phase 10 — Sound (films only)

Per `references/sound-design.md`. Master to −14 LUFS integrated, true peak ≤ −1 dBTP.
For animated subjects `scripts/sound.py` designs it from the motion (Doppler, distance, pan,
whoosh at the closest approach) and masters it; bring CC0 loops with `--engine` / `--ambience`.

## Phase 11 — QC (films only)

```bash
python3 scripts/qc_report.py --video dist/film.mp4 --expect-fps 24 --json qc/final.json
```

Blockers: black frames, frozen segments, res/fps mismatch, LUFS off by > 2. Fix and re-encode.

## Phase 12 — Delivery pack (gate G4)

```bash
python3 scripts/pack_shot.py --dir packs/S010 --move orbit --subject "..." --keep "shape, label, lighting" --model higgsfield
```

`--model kling` writes `kling.json` (documented fields only), `--model reference` needs the guide clip,
`--model generic` puts the move in the prompt.

Pack = plate(s), mask, `prompt.txt`, `preset.txt`, `negative.txt`, `README.md`, `still.json`. Preset
names in `presets/higgsfield_map.json` were verified on higgsfield.ai/camera-controls on 2026-11-28;
catalogs change, so re-verify before trusting them. Report the plate_lint result.

Only for a finished film (on request): `scripts/encode_delivery.py` writes ProRes 422 HQ, H.264, WebM
and a contact sheet. Report exact paths, durations, sizes and the LUFS reading.

## MCP discipline

| Need | Capability |
| --- | --- |
| Inspect scene state | inspect scene, look at the result |
| Build or modify | run code (small, idempotent, saved first) |
| Find a CC0 asset | search and import assets (ahujasid only) |
| Check the result | look from the render camera, not the viewport |

Headless `bpy` for anything repeated: builds, plates, validation, final renders. MCP is for
decisions; the CLI is for volume.

## Failure playbook

`references/troubleshooting.md`. Top three: black render (camera outside the scene, clip end), a
build over budget (merge objects, share materials), a crushed plate (lift the floor or use the
`packshot` profile for an intentional black background).

## Reference index

Load only what the step needs, one file at a time. Paths are relative to this skill folder.

- `references/director.md` — Director mode: stages, gates, looks, the critic, proxies and real assets
- `references/motion.md` — physical motion (vehicle, drone, object), paths, camera, sound from the motion
- `references/intake.md` — the six questions, defaults and rules (Phase 1)
- `references/video-models.md` — carry modes, the four packs, baked moves, guide clips, your own model
- `references/higgsfield.md` — plates for image-to-video: targets, presets, prompt formula, failures
- `references/camera-moves.md` — eleven moves: duration, speed, easing, rig, failure (Phase 6)
- `references/forced-perspective.md` — exaggeration, dolly zoom, FOV, vertical sensor (Phase 4)
- `references/mcp-backends.md` — ahujasid vs official Blender Lab, capabilities and names
- `references/blender-api.md` — bpy patterns that do not break
- `references/cinematography.md` — lenses, moves, continuity
- `references/lookdev-lighting.md` — PBR, HDRI, three-point
- `references/render-pipeline.md` — engine settings, passes, outputs
- `references/sound-design.md` — foley, mix, loudness
- `references/quality-gates.md` — checklists G1–G4
- `references/assets-and-licensing.md` — free sources, CC0, attribution
- `references/troubleshooting.md` — symptom → cause → fix
- `templates/<name>/` — brief, shotlist and procedural `scene.py` (the rich scenes)
- `presets/` — camera, light and look JSON for `scripts/apply_preset.py`; `lookdev/` looks for Director mode; `higgsfield_map.json`
- `cookbook/` — six recipes with a definition of done
