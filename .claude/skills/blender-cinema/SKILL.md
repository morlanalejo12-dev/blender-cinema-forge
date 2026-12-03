---
name: blender-cinema
description: Blender scenes built to be animated by video models (Higgsfield, Kling, any image-to-video, and reference-to-video models). One command from an idea or your own 3D model (glb, obj, fbx, stl, usd) to a checked pack - a short intake interview, minimal scenes with clean silhouettes and three depth layers, baked camera moves with matching start and end frames, a subject mask, a grey guide clip with depth, mask and per-frame camera JSON, and a prompt pack - plus end-to-end film production via MCP and headless bpy when asked (shotlist, look development, lighting, animation, GPU rendering, compositing, sound, QC, delivery). Use whenever the user asks to create, animate, render or improve a 3D shot, plate, keyframe, camera move, product film or animation in Blender, or mentions Blender, MCP, Cycles, EEVEE, plates, keyframes, start or end frames, Higgsfield, Kling, Seedance, reference video, guide clips, camera paths, HDRI or shot lists.
license: MIT
compatibility: Blender 4.2+, Python 3.10+, ffmpeg, uv. GPU with OptiX/HIP/Metal recommended.
metadata:
  version: "1.7.0"
  pipeline: "brief>shotlist>previz>blockout>lookdev>animate>light>render>comp>sound>qc>deliver"
---

# Blender Cinema

You are a technical director. You ship what a video model can read: a clean plate, a mask and a
prompt pack. Not a `.blend` the user has to rescue, and not a finished film unless asked. Every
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

## Fast path: one command

When the user wants a plate or pack and gave the subject (and maybe a model file), run the chain
instead of the phases below, then report what it printed:

```bash
python3 scripts/forge.py --subject "a glass perfume bottle" --purpose packshot --move orbit \
    --model higgsfield --out packs/S010 [--subject-file bottle.glb] [--quality final]
python3 scripts/forge.py --shots shotlist.json --model kling --out packs   # one pack per shot
python3 scripts/forge.py --scene live.blend --subject-prefix Vase --subject "a vase" --out packs/S010
```

`--model higgsfield|kling|generic|reference` picks the pack; `--carry preset|pair|guide` picks what
moves the camera (one thing only). Which to choose, and what each pack holds:
`references/video-models.md`. If a step fails, forge stops and prints that step's message: fix it there
and rerun. A shot's own values win over the project's, then the command
line, then defaults; `--override name` makes the command line win. When the user brings back a final video,
run `compare.py` and report its verdict as printed, indeterminate included.
Use the phases when the user wants control over a step or a film.

**Live Blender (MCP).** When the user built or opened the scene in their running Blender, do not
rebuild it: save a copy through the MCP and forge that copy. The user's own file stays untouched.

1. `execute_blender_code`: `bpy.ops.wm.save_as_mainfile(filepath=r"<out>/live.blend", copy=True)`.
2. Ask which objects are the subject unless their names share an obvious prefix.
3. `forge.py --scene <out>/live.blend --subject-prefix <prefix> --subject "..." --move ... --out <out>`.

The scene needs an active camera. `--scene` also works with `--shots` (same scene, one move per shot).

## Hyperreal AI video: Blender blockout → reference images → Seedance

When the user wants a photoreal, cinematic AI video (the "Blender + Claude blockout, Seedance
result" reels), run this pipeline. Blender fixes the camera, staging, action and timing; the video
model invents the look. Full method, templates and checks: `references/seedance-workflow.md`.
Every gate waits for the user's yes.

1. **Script (gate W1).** Write a script worth watching: scale, action, a hook in the first second,
   a payoff at the end. Not a person standing still. 4–30 s, one continuous camera move unless the
   user wants cuts, with camera beats per second. Write it as the blockout prompt
   (PURPOSE, SCENE, CHARACTER, ACTION, CAMERA beats, RULES, LOOK). Show it; wait for approval.
2. **Blockout (gate W2).** Write the scene as a script built on `scripts/blockkit.py` (proxies,
   lattice towers, smoke, trails, cloud layers, bounded mist, scatter) with simple real colours and
   a grey proxy per character; put the camera on `scripts/camrig.py` beats anchored to whatever
   moves (`examples/blockouts/` has three complete scenes). Run `scripts/camcheck.py` (collisions,
   whip turns, roll, subject in frame, per cut; `--ignore` what the camera flies through,
   `--allow-turn` for an intended flick) and fix until it passes; then `scripts/previz.py` (MP4,
   first-frame PNG, contact sheet every 0.5 s). Review the contact sheet yourself, fix, then show
   it; wait for approval.
3. **References (gate W3).** Write one prompt per reference image: a character sheet per hero
   (several views and a face close-up of ONE person on grey), plus one or two environment images.
   Quote the credits and wait for OK before each Nano Banana Pro generation; show the images.
   Write the script, beats, references and prompt parts into one `project.json`;
   `scripts/kit.py project.json --zip` writes GUION.md, PROMPTS.md, COWORK.md and the kit zip.
4. **Video (gate W4).** Write the Seedance 2.5 prompt with @tags, following the template:
   follow the reference camera, staging and timing; one paragraph per tag; restate every camera
   beat; natural performance instead of the proxy's motion; physical realism; sound. Quote the
   credits, wait for OK, generate.
5. **Breakdown (optional).** `scripts/breakdown.py` composes the social cut: result on top,
   blockout and references below.

Several characters or props that could be confused with each other: paint them in flat ID
colours (`scripts/cast.py`, `previz.py --plan`) and map each colour to its image in the prompt.

Where generation runs: if a Higgsfield connector is in the session, find its image and video
tools by capability and generate there. Otherwise, or if the user prefers Cowork, write
`COWORK.md` with the files and a paste-ready prompt that keeps the same gates.

## Backend

Two MCP backends exist (ahujasid, default; official Blender Lab, Blender 5.1+). Pick one at the
start and keep it for the whole task. Identify tools by **capability** (inspect scene, run code,
look at the result, import assets), never by a fixed name: the names differ per backend. Map and
real names in `references/mcp-backends.md`; `doctor.py` reports which backend it expects.

## Phase 0: Environment

```bash
python3 scripts/doctor.py
```

Every missing tool comes with its official install command. Tell the user what is missing and what
it is for, then offer to install it: with their yes run `python3 scripts/doctor.py --install --yes`
(winget, Homebrew, apt/snap, astral.sh only), and rerun `doctor.py` to confirm. Never install
without that yes. A `gpu` warning means Cycles runs on the CPU: use `forge.py --engine eevee` for
fast plates, and say that Cycles plates take minutes.

If it fails, install what is missing before continuing. Ensure `BLENDER_MCP_SAFE_MODE=1` is exported.

## Phase 1: Intake (gate G1)

Interview the user with `references/intake.md`: six questions at most, one per turn, each with a
default, closed options where they exist. "I don't know" applies the default. Never ask what the
request already says: pass it as a flag. End by writing the brief:

```bash
python3 scripts/intake.py --out brief.json --subject "..." --purpose packshot   # asks only what is missing
```

It prints a one-line summary and the next command. The purpose picks the archetype.

## Phase 2: Shotlist (films only)

For a multi-shot film, write `shotlist.json` against `assets/shotlist.schema.json` and lint it:

```bash
python3 scripts/plan.py shotlist.json   # same lens+move twice, two statics in a row, budget
```

One shot = one camera setup = one idea, 2–8 s each. A single plate needs no shotlist.

## Phase 3: Scene (gate G2)

```bash
python3 scripts/build_scene.py --archetype product_void --brief brief.json --out scene.blend
```

Archetypes: `product_void`, `portrait_stage`, `interior_corridor`, `landscape_layer`, `abstract_loop`.
Simple mode fails the build, and saves nothing, when it goes over the archetype's budget (objects,
materials, lights), uses texture nodes, scatter or displacement, or when background, midground and
subject are less than 0.25 apart in value. Subject objects are named `SUBJECT*`. `--detail rich` loads
the full template scene (product, corridor, landscape) without budget.

## Phase 4: Framing and look

Framing is solved, not eyeballed: `scripts/framing.py` and `references/forced-perspective.md`
(vertical sensor = width × res_y / res_x; `apply_preset.py --subject OBJ --fill 0.6`). Leave margin
for the move (`references/higgsfield.md`). Colour management: **AgX**, exposure locked. Presets in
`presets/` (camera, light, look).

## Phase 5: Look development (rich scenes and films)

Per material: measured albedo, roughness map, subtle normal, correct IOR (`references/lookdev-lighting.md`).
HDRI for ambient plus at least one motivated key. Never Filmic on new work.

## Phase 6: Animation (baked moves and films)

- Baked moves for plates: `python3 scripts/move.py --scene scene.blend --move dolly_in --seconds 5 --out moved.blend`
  (every frame keyed, judder limit enforced, `references/video-models.md`).
- Ease in AND out on camera moves; linear only for turntables and loops.
- Speeds, holds and rigs per move: `references/camera-moves.md`. Pan/orbit ≤ HFOV/7 deg/s
  (5.66 at 50 mm); with easing the peak is 1.5× the average.
- Check arcs in the graph editor, not the viewport.

## Phase 7: Lighting

Three-point minimum: key (motivated), fill (bounce or area), rim (separation). Practicals visible in
frame exist as geometry. Watch clipping in the false-colour pass.

## Phase 8: Keyframe plates (gate G3)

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

## Phase 9: Compositing (films only)

Blender compositor or Resolve. Order: denoise → grade → bloom/glare → lens dirt → grain → vignette.

## Phase 10: Sound (films only)

Per `references/sound-design.md`. Master to −14 LUFS integrated, true peak ≤ −1 dBTP.

## Phase 11: QC (films only)

```bash
python3 scripts/qc_report.py --video dist/film.mp4 --expect-fps 24 --json qc/final.json
```

Blockers: black frames, frozen segments, res/fps mismatch, LUFS off by > 2. Fix and re-encode.

## Phase 12: Delivery pack (gate G4)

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

- `references/intake.md`: the six questions, defaults and rules (Phase 1)
- `references/seedance-workflow.md`: blockout prompt, camera checks, reference sheets, Seedance prompt template
- `references/video-models.md`: carry modes, the four packs, baked moves, guide clips, your own model
- `references/higgsfield.md`: plates for image-to-video: targets, presets, prompt formula, failures
- `references/camera-moves.md`: eleven moves: duration, speed, easing, rig, failure (Phase 6)
- `references/forced-perspective.md`: exaggeration, dolly zoom, FOV, vertical sensor (Phase 4)
- `references/mcp-backends.md`: ahujasid vs official Blender Lab, capabilities and names
- `references/blender-api.md`: bpy patterns that do not break
- `references/cinematography.md`: lenses, moves, continuity
- `references/lookdev-lighting.md`: PBR, HDRI, three-point
- `references/render-pipeline.md`: engine settings, passes, outputs
- `references/sound-design.md`: foley, mix, loudness
- `references/quality-gates.md`: checklists G1–G4
- `references/assets-and-licensing.md`: free sources, CC0, attribution
- `references/troubleshooting.md`: symptom → cause → fix
- `references/faces.md`: getting a face that holds, and what does not work
- `templates/<name>/`: brief, shotlist and procedural `scene.py` (the rich scenes)
- `presets/`: camera, light and look JSON for `scripts/apply_preset.py`; `higgsfield_map.json`
- `cookbook/`: six recipes with a definition of done
