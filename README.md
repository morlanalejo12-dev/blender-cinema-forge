# Blender Cinema Forge

> Video models don't fail at motion. They fail at what they can't read. This skill turns an idea, or
> your own 3D model, into what a video model reads best: a clean start plate, a matching end frame,
> a subject mask, a grey guide clip with depth and the exact camera path, and a prompt pack. Checked
> before you upload. Free, local, one command.

[![CI](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Blender](https://img.shields.io/badge/blender-4.2%2B%20%C2%B7%20tested%204.2%2C%204.5%2C%205.2-orange)](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/smoke-render.yml)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)](CONTRIBUTING.md)

A Claude Code skill (and a set of plain Python scripts) for Higgsfield, Kling, any image-to-video model
and reference-to-video models.

## Made with the skill

<table>
  <tr>
    <td align="center" width="25%"><a href="showcase/calving/before-after.mp4"><img src="showcase/calving/preview.gif" alt="CALVING: final video above, Blender previz below" width="100%"></a></td>
    <td align="center" width="25%"><a href="showcase/ascent/before-after.mp4"><img src="showcase/ascent/preview.gif" alt="ASCENT: final video above, Blender previz below" width="100%"></a></td>
    <td align="center" width="25%"><a href="showcase/retake/before-after.mp4"><img src="showcase/retake/preview.gif" alt="RETAKE: final video above, Blender previz below" width="100%"></a></td>
    <td align="center" width="25%"><a href="showcase/floodline/before-after.mp4"><img src="showcase/floodline/preview.gif" alt="FLOODLINE: final video above, Blender previz below" width="100%"></a></td>
  </tr>
  <tr>
    <td align="center"><b>CALVING</b><br><sub>15 s · one shot</sub></td>
    <td align="center"><b>ASCENT</b><br><sub>33 s · one shot</sub></td>
    <td align="center"><b>RETAKE</b><br><sub>30 s · 7 shots</sub></td>
    <td align="center"><b>FLOODLINE</b><br><sub>30 s · 10 shots · 21:9</sub></td>
  </tr>
</table>

Bottom half: the Blender previz the skill built. Top half: the video Seedance 2.5 made from it. Click a
preview for the full video with sound. Credits, references and how each one was made:
[`showcase/`](showcase/README.md).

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

Blender does not need to be on PATH: forge finds it in the usual install folders, or set `BLENDER` to
the executable. On Windows, run the commands with `py` or `python` instead of `python3`.

## Director mode: design in stages, not "magic generic city"

Ask for a scene in one go and you get the average scene. Director mode builds it the way a designer
does, and stops at every gate for you to choose:

```bash
python3 $S/scripts/director.py init --dir projects/docks --subject "a container crane" \
    --north "night docks in the rain" --ref frame.jpg --purpose establishing
python3 $S/scripts/director.py blockout --dir projects/docks     # 4 compositions in grey
python3 $S/scripts/director.py pick --dir projects/docks --stage blockout --choice C --why "negative space"
python3 $S/scripts/director.py looks --dir projects/docks        # 4 looks on that framing
python3 $S/scripts/director.py build --dir projects/docks --subject-file crane.glb --credit "..."
python3 $S/scripts/director.py deliver --dir projects/docks --move orbit --model kling
```

When the subject moves by itself, an optional `animate` stage goes between build and deliver: a car
passing the lens or a drone flying over it, with speed, braking and cornering limits, wheels that
roll and steer, a drone that tilts into its thrust, a camera that keeps, tracks or chases, a
handheld shake, and sound designed from the same motion (engine pitch, Doppler, distance, pan, a
whoosh at the closest approach, mastered to −14 LUFS). Three variants, each with a grey preview
clip and its sound, to choose the timing before anything is rendered:

```bash
python3 $S/scripts/director.py animate --dir projects/docks --rig vehicle --path pass_by
python3 $S/scripts/director.py pick --dir projects/docks --stage animate --choice normal --why "real pass"
python3 $S/scripts/director.py deliver --dir projects/docks          # reference pack of the baked motion
python3 $S/scripts/director.py deliver --dir projects/docks --film   # or render it, with the sound
```

Rigs, paths and the sound: [`references/motion.md`](.claude/skills/blender-cinema/references/motion.md).

Every stage renders a contact sheet and scores each option with a critic that measures what makes
an image generic (flat values, mid-grey mass, no separation, flat modelling, no colour idea,
default framing) and how close it is to your reference, with one concrete fix per problem. Looks
are suggested to differ on purpose, with a wild card. Your model enters last, onto the framing and
light you already chose. Everything you picked, and why, is in `project.json`. In Claude Code: "use
Director mode" or just say the first try looked generic. How it works:
[`references/director.md`](.claude/skills/blender-cinema/references/director.md).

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
| `scripts/director.py` | Director mode: reference, blockout, looks, build and deliver stages with picks, reasons and `project.json` |
| `scripts/critic.py` · `imgstats.py` | Generic score with concrete fixes, reference match; ffmpeg only, no numpy |
| `scripts/blockout.py` · `lookdev.py` | Four grey compositions; eight camera-relative looks (`presets/lookdev/`) |
| `scripts/motion.py` · `animate.py` · `sound.py` | Physical motion for vehicles, drones and objects, camera keep/track/chase with shake, sound from the motion; `forge.py --move baked` |
| `scripts/reference.py` · `contact_sheet.py` · `asset_swap.py` | Reference palette, lettered sheets, proxy to real model with framing kept and `CREDITS.md` |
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

## Showcase

| Project | Length | Previz | References | Higgsfield credits |
| --- | --- | --- | --- | --- |
| [CALVING](showcase/README.md#calving) | 15 s, one shot | camera, kayak route, collapse timing | 3 | 111 |
| [ASCENT](showcase/README.md#ascent) | 33 s, one shot | launch to 21 s, then a video extension | 4 | 239 |
| [RETAKE](showcase/README.md#retake) | 30 s, 7 shots | cuts, POV changes, slow motion | 6 | 222 |
| [FLOODLINE](showcase/README.md#floodline) | 30 s, 10 shots, 21:9 | trailer edit, colour-ID cast | 6 | 222 |

Credits are Higgsfield list prices for the generations in the final video (720p, December 2026).
New projects go in [`showcase/`](showcase/README.md).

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
Kenney) or CC-BY with automatic attribution in `CREDITS.md`. Third-party tools: Blender (GPL), ffmpeg (LGPL/GPL), `mcp-for-blender`
(GPL-3.0-or-later from 2.4.0, MIT up to 2.3.4), the official Blender Lab MCP (GPL-3.0). Pan-speed rule
from RED Digital Cinema, cited in `camera-moves.md`. Kling field names from the ComfyUI and AI SDK
docs, cited in `presets/models.json`. See
[`assets-and-licensing.md`](.claude/skills/blender-cinema/references/assets-and-licensing.md).

## License

Blender, Claude and Higgsfield names and logos in the showcase videos are trademarks of their owners,
used only to say which tools each video was made with.

MIT. The MCP add-on (`mcp-for-blender`) is third-party and not affiliated with the Blender Foundation.
