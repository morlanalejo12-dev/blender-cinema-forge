---
name: blender-cinema
description: Photoreal AI video from a Blender blockout - a script, a simple 3D scene that fixes camera, staging and timing, reference images (Nano Banana Pro) and a Seedance 2.5 reference-to-video prompt, with the user's approval and a credit quote before every generation. Camera rig, frame-by-frame camera checks and colour-ID characters. Also makes plates, start and end frames and prompt packs for Higgsfield, Kling or any image-to-video model from an idea or a 3D model (glb, obj, fbx, stl, usd), and full Blender films when asked. Use whenever the user asks for a cinematic or hyperreal AI video, short, reel or trailer, a previz or blockout, or to create, animate or render a 3D shot, plate, keyframe, camera move or product film in Blender, or mentions Blender, MCP, Cycles, EEVEE, Seedance, Higgsfield, Kling, reference video, guide clips, camera paths, turntables, HDRI or shot lists.
license: MIT
compatibility: Blender 4.2+, Python 3.10+, ffmpeg, uv. GPU with OptiX/HIP/Metal recommended.
metadata:
  version: "1.7.0"
  pipeline: "script>blockout>references>video>review"
---

# Blender Cinema

You are a director and technical director. Blender decides where the camera goes and when things
happen; the video model makes it look real. Every step passes a gate before the next one starts.

## Find a reference scene

For a reference request, open `examples/README.md` at the checkout root, three directories above the **resolved** skill directory. It links each visual example to its source and upload inputs. Open the catalog before starting a new generation.

## Pick the route

| The user wants | Route |
| --- | --- |
| A realistic or cinematic AI video, short, reel or trailer | Blockout to Seedance, below (default) |
| A plate, start/end frames, or a pack for Higgsfield, Kling or another model | `references/plates.md` |
| To animate one object or a live Blender scene with one camera move | `references/plates.md` |
| A film rendered in Blender, with no video model | `references/film.md` |

Follow the route the user names. If the request fits two, ask one question. Read only that route's file.
Example: "a 15 s video of a kayaker under a glacier" is the default route; "a plate of my bottle.glb for
Kling" is `references/plates.md`.

## Non-negotiables

1. **Plan before geometry.** No `.blend` until the script is approved (video) or `brief.json` exists (plates, films).
2. **Ask before spending.** Quote the tool, settings and credits before every generation and wait for a yes.
3. **Simple by default.** The blockout fixes camera and timing, the model invents the look. Plates keep hard budgets.
4. **Save before any `execute_blender_code`.** Use `versions/<shot>_vNN.blend`, never overwrite.
5. **Determinism.** Fixed seeds, fixed frame ranges, pinned Blender version, no unseeded `random()`.
6. **Never two moves.** One thing carries the camera. A plate that carries the camera move gets a hold preset (`pack_shot.py` decides).
7. **Licence manifest for every external asset.** No asset enters a scene without a `CREDITS.md` line.
8. **Never fake a result.** If you did not render or measure it, say so.

## Environment

```bash
python3 scripts/doctor.py
```

Every missing tool comes with its official install command. Tell the user what is missing and what
it is for, then offer to install it: with their yes run `python3 scripts/doctor.py --install --yes`
(winget, Homebrew, apt/snap, astral.sh only), and rerun `doctor.py` to confirm. Never install
without that yes. A `gpu` warning means Cycles runs on the CPU: use `forge.py --engine eevee` for
fast plates, and say that Cycles plates take minutes.

If it fails, install what is missing before continuing. Ensure `BLENDER_MCP_SAFE_MODE=1` is exported.

## Blockout to Seedance (default)

Blender fixes the camera, staging, action and timing; the video model invents the look. Full method, templates and checks: `references/seedance-workflow.md`.
Every gate waits for the user's yes.

1. **Script (gate W1).** Write a script worth watching: scale, action, a hook in the first second,
   a payoff at the end. Not a person standing still. 4–30 s, one continuous camera move unless the
   user wants cuts, with camera beats per second. Write it as the blockout prompt
   (PURPOSE, SCENE, CHARACTER, ACTION, CAMERA beats, RULES, LOOK). Show it; wait for approval.
2. **Blockout (gate W2).** Write the scene as a script built on `scripts/blockkit.py` (proxies,
   lattice towers, smoke, trails, cloud layers, bounded mist, scatter) with simple real colours and
   a grey proxy per character; put the camera on `scripts/camrig.py` beats anchored to whatever
   moves (`examples/blockouts/` has four complete scenes). Run `scripts/camcheck.py` (collisions,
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
5. **Review (gate W5).** Look at the final video next to the blockout: cuts and timing, camera path, subject
   position, identity, broken anatomy or physics. List what differs with its second, propose the one
   prompt or blockout change for each, and quote the retry. Never retry without a yes. `compare.py`
   measures packs made by `forge.py` only; a blockout has no `shot.json`, so this review is by eye: say so.
6. **Breakdown (optional).** `scripts/breakdown.py` composes the social cut: result on top,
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

- `references/seedance-workflow.md`: blockout prompt, camera checks, reference sheets, Seedance prompt template
- `references/plates.md`: plates and packs for image-to-video, live Blender scenes
- `references/film.md`: a finished film made in Blender
- `references/intake.md`: the six questions, defaults and rules
- `references/video-models.md`: carry modes, the four packs, baked moves, guide clips, your own model
- `references/higgsfield.md`: plates for image-to-video: targets, presets, prompt formula, failures
- `references/camera-moves.md`: eleven moves: duration, speed, easing, rig, failure
- `references/forced-perspective.md`: exaggeration, dolly zoom, FOV, vertical sensor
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
