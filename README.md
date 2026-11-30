<p align="center">
  <img src="assets/logo-wordmark.svg" alt="cinema·forge — Blender blockout to AI video" width="640">
</p>

# Blender Cinema Forge

> Video models don't fail at motion. They fail at what they can't read. This skill turns an idea, or
> your own 3D model, into what a video model reads best: a Blender blockout with the exact camera,
> staging and timing, reference sheets and a prompt written for the model. Checked frame by frame
> before you spend a credit. Free, local, open source.

[![CI](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Blender](https://img.shields.io/badge/blender-4.2%2B%20%C2%B7%20tested%204.2%2C%204.5%2C%205.2-orange)](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/smoke-render.yml)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)](CONTRIBUTING.md)

A Claude Code skill (and a set of plain Python scripts) for Seedance, Higgsfield, Kling, any
image-to-video model and reference-to-video models.

## Blockout → photoreal video

The method behind the "Blender + Claude previz, AI result" reels, as a pipeline with an approval
gate at every step:

1. **Script.** Camera beats per second, with scale, one clear action and a payoff.
2. **Blockout.** Primitives and simple real colours in Blender, a grey proxy per character, one
   camera on eased beats anchored to whatever moves (`camrig.py`), built from a kit
   (`blockkit.py`: proxies, lattice towers, smoke, trails, cloud layers, bounded mist).
3. **Checks.** `camcheck.py` reads the camera frame by frame: collisions, whip turns, roll, subject in
   frame, cut by cut. `previz.py` renders the MP4, the first frame and a contact sheet every 0.5 s.
4. **References and prompt.** `kit.py` turns one `project.json` into the script, the reference-sheet
   prompts, the Seedance 2.5 prompt (one paragraph per job, every camera beat restated) and a
   paste-ready brief for Claude Cowork with the Higgsfield connector.
5. **Video.** Seedance 2.5 reference-to-video: the blockout drives camera and timing, the images drive
   the look. Credits are quoted and approved before every generation.

| CALVING · 15 s · one shot | ASCENT · 30 s · one shot | RETAKE · 30 s · seven cuts |
| --- | --- | --- |
| ![CALVING blockout](docs/media/calving_blockout.jpg) | ![ASCENT blockout](docs/media/ascent_blockout.jpg) | ![RETAKE blockout](docs/media/retake_blockout.jpg) |
| A kayaker, a 70 m glacier wall, a collapsing ice tower and the wave she surfs | A launch at dawn, through the clouds to stage separation and the booster flip | A 1 vs 4 bombsite retake: sniper flick, flashbang, slow-motion wallbang, last-second defuse |

Blockout contact sheets, one frame every half second. The scenes are in
[`examples/blockouts/`](examples/blockouts/); the Seedance results go next to them as they are made.

```bash
blender -b --factory-startup -P examples/blockouts/calving.py -- --out calving.blend
blender -b calving.blend -P .claude/skills/blender-cinema/scripts/camcheck.py -- --subject PADDLER
blender -b calving.blend -P .claude/skills/blender-cinema/scripts/previz.py -- --out previz/previz.mp4
python3 .claude/skills/blender-cinema/scripts/kit.py examples/blockouts/calving.json --zip
```

## Plates and packs

![One command: your model in, start plate, end plate, mask, guide clip and depth out](docs/media/forge.jpg)

Top: start plate, end plate of the baked orbit, subject mask. Bottom: a frame of the guide clip and of
the depth clip. Subject: Blender's Suzanne exported to `.glb` and passed with `--subject-file`.

## One command

```bash
S=.claude/skills/blender-cinema
python3 $S/scripts/forge.py --subject "a glass perfume bottle" --subject-file bottle.glb \
    --move orbit --model kling --out packs/S010
```

Under a minute on a laptop CPU at draft quality (measured on an i7-12650H: 24 s for one plate, 54 s
for a start/end pair). You get `packs/S010/` with the plates, the mask, `prompt.txt`,
`negative.txt`, the model-specific file (`preset.txt`, `kling.json` or the guide clip) and a `README.md`
that says what to upload where. No model file? Leave out `--subject-file` and the scene uses a clean
placeholder. In Claude Code, just ask: `/blender-cinema` "make a Kling pack of my bottle.glb orbiting".

A whole short or trailer: `forge.py --shots shotlist.json --model higgsfield --out packs` writes one
pack per shot (`packs/S010`, `packs/S020`, ...) from a [shot list](.claude/skills/blender-cinema/assets/shotlist.schema.json).

Your own scene, or the one open in Blender: `forge.py --scene my.blend --subject-prefix Vase ...` runs
the move, plates and pack on a copy of it. With the MCP connected, Claude saves a copy of the live
scene and forges that, so the file you are working on is never touched.

Blender does not need to be on PATH: forge finds it in the usual install folders, or set `BLENDER` to
the executable. On Windows, run the commands with `py` or `python` instead of `python3`.

## Why it helps

- **The camera does exactly what you asked.** `move.py` bakes the move (dolly, truck, crane, orbit, pan,
  turntable, crash zoom, rack focus) and renders start and end frames that match it, under the judder limit.
- **Never two moves.** A preset and a baked move fight. The pack picks one carrier: the preset, the
  start/end pair, or the guide clip, and the prompt never describes a camera the files already carry.
- **Your product stays your product.** Bring a `.glb`, `.obj`, `.fbx`, `.stl`, `.ply` or `.usd`: it is
  scaled, placed on the set and framed by a solver, with a mask for the video model.
- **Nothing bad gets uploaded.** `plate_lint.py` rejects plates with crushed blacks, clipping, the
  wrong aspect or no margin for the move.
- **Readable scenes.** Minimal sets with hard budgets and three depth layers at least 0.25 apart in
  value; over budget, the build fails.
- **Real data for camera-conditioned models.** `camera.json` per frame, in Blender and OpenCV
  conventions, with pixel intrinsics.

## Packs

| `--model` | Camera carried by | You upload |
| --- | --- | --- |
| `higgsfield` | a Camera Controls preset verified on higgsfield.ai (16 names, with date) | start plate + `preset.txt` |
| `kling` | the start/end pair (`image_tail`), or `camera_control` for truck and crane | plates + `kling.json` fields |
| `generic` | the start/end pair, or the prompt | plates + prompt |
| `reference` | a grey guide clip (+ depth, mask, `camera.json`) | start plate + `guide.mp4` |

Details and the rules behind each: [`video-models.md`](.claude/skills/blender-cinema/references/video-models.md).
Model-specific fields come only from public docs, with the source and date in
[`presets/models.json`](.claude/skills/blender-cinema/presets/models.json).

## Step by step

Every step of `forge.py` is a script you can run alone:

```bash
python3 $S/scripts/intake.py --out brief.json --subject "a ceramic vase" --purpose packshot
python3 $S/scripts/build_scene.py --archetype product_void --brief brief.json --out scene.blend [--subject-file vase.glb]
python3 $S/scripts/move.py --scene scene.blend --move dolly_in --seconds 5 --out moved.blend
blender -b moved.blend -P $S/scripts/still.py -- --out packs/S010 --shot S010 --pair --mask
blender -b moved.blend -P $S/scripts/guide.py -- --out packs/S010 --depth --mask
python3 $S/scripts/pack_shot.py --dir packs/S010 --subject "a ceramic vase" --model reference
```

Setup: [`INSTALL.md`](INSTALL.md). Walkthrough: [`TUTORIAL.md`](TUTORIAL.md).

## What's included

| Piece | What it does |
| --- | --- |
| `scripts/forge.py` | The whole chain in one command, or a whole shot list with `--shots`; stops at the first failing step |
| `scripts/intake.py` | Six-question interview with defaults; writes a validated `brief.json` |
| `scripts/build_scene.py` | Five archetypes with hard budgets; `--subject-file` brings your model |
| `scripts/move.py` | Thirteen baked camera moves, every frame keyed, HFOV/7 judder limit |
| `scripts/still.py` | Start plate (`plate`, `clay`, `control`), video aspects, start/end pair, `--mask` |
| `scripts/guide.py` | Guide clip, depth clip, mask clip and per-frame `camera.json` |
| `scripts/plate_lint.py` | Plate QC with `plate`/`clay`/`packshot` profiles: aspect, centre levels, clipping, margin |
| `scripts/pack_shot.py` | Packs for `higgsfield`, `kling`, `generic` and `reference` |
| `scripts/framing.py` | Distance for a framing, FOV, dolly zoom, pan speed limit |
| `SKILL.md` + `references/` | Twelve phases, four gates; intake, camera moves, perspective, video models, MCP backends |
| `scripts/selfcheck.sh` | Every path above end to end, plus the film colour paths; runs in CI on Blender 4.2, 4.5 and 5.2 |
| `scripts/render_sequence.py` · `encode_delivery.py` | Optional, for a finished film only: DPX master, ProRes, H.264 |

## Why plates and not finished renders

1. The video model makes the motion; your files should say where the camera goes, once.
2. Grain, bloom and vignette get amplified or boil; they belong after the model, not before.
3. A model separates layers by value: three clear layers beat a detailed, busy scene.
4. A plate costs seconds on a laptop CPU; a 96-frame film costs an hour and a half.
5. A plate can be linted before upload; a bad generation can only be regenerated.

## What it does not do (yet)

- It does not call any video model or upload anything: you upload the pack. No API keys, no credits.
- No rigging, sculpting, retopology, UVs or engine export. For that, use a general pack such as `cc-blender-skill`.
- `fpv`, `bullet_time`, `pov` and `parallax_slide` are not baked: they stay presets or prompt text.
- Kling `camera_control` is mapped only for truck and crane; public docs disagree on pan, tilt and zoom.
- Human faces from primitives come out abstract: bring a model.
- Tested in CI with Blender 4.2.22, 4.5.3 and 5.2.2; other versions are untested.
- Preset names and API fields were verified on one date; catalogs change.

Per-version and per-backend detail in [`COMPAT.md`](COMPAT.md). Missing something?
[Open an issue](https://github.com/morlanalejo12-dev/blender-cinema-forge/issues/new/choose).

## Gallery

| Clay plate → neutral plate → graded result | |
| --- | --- |
| ![Clay plate of the bottle](gallery/plate_clay.jpg) | ![Neutral plate of the bottle](gallery/plate_neutral.jpg) |
| ![Graded result of the bottle](gallery/product.jpg) | Three stages of the same frame: shape, the plate you upload, the final look |

| Establishing shot at sunset | Sci-fi corridor |
| --- | --- |
| ![Lighthouse on a cliff at sunset, low sun over the sea](gallery/landscape.jpg) | ![Octagonal corridor with cyan strips and an amber door](gallery/corridor.jpg) |

The GIF is a source render, not a model's output:

![Source render: a glass bottle turning on a black plinth, Cycles](docs/media/demo.gif)

Preset, samples and minutes for every render in [`gallery/`](gallery/README.md).

## Docs

[`SKILL.md`](.claude/skills/blender-cinema/SKILL.md) (the phases) ·
[`references/`](.claude/skills/blender-cinema/references/) ·
[`cookbook/`](.claude/skills/blender-cinema/cookbook/) ·
[`presets/`](.claude/skills/blender-cinema/presets/README.md) ·
[`ARCHITECTURE`](docs/ARCHITECTURE.md) · [`SECURITY`](SECURITY.md) · [`CHANGELOG`](CHANGELOG.md) ·
[`ROADMAP`](ROADMAP.md) · [`CONTRIBUTING`](CONTRIBUTING.md) · [`CODE_OF_CONDUCT`](CODE_OF_CONDUCT.md) ·
[`prompts/`](prompts/) (install prompt and the original build prompt, kept verbatim in Spanish) ·
[`LAUNCH`](LAUNCH.md)

## Credits

Scenes and materials are procedural. External assets only CC0 (Poly Haven, ambientCG, Poly Pizza,
Kenney) or CC-BY with automatic attribution in `CREDITS.md`. The social image title is rendered with
Blender's built-in font. Third-party tools: Blender (GPL), ffmpeg (LGPL/GPL), `mcp-for-blender`
(GPL-3.0-or-later from 2.4.0, MIT up to 2.3.4), the official Blender Lab MCP (GPL-3.0). Pan-speed rule
from RED Digital Cinema, cited in `camera-moves.md`. Kling field names from the ComfyUI and AI SDK
docs, cited in `presets/models.json`. See
[`assets-and-licensing.md`](.claude/skills/blender-cinema/references/assets-and-licensing.md).

## License

MIT. The MCP add-on (`mcp-for-blender`) is third-party and not affiliated with the Blender Foundation.
