# <img src="docs/media/forge-mark.svg" width="36" height="36" alt=""> Blender Cinema Forge

Plan a shot in Blender and give a video model a visual reference for the framing, camera move and timing. Forge exports reference frames, masks and motion guides. Run the scripts locally or use them from Claude Code.

[Install Forge](INSTALL.md) · [Make your first shot](TUTORIAL.md) · [Explore the films](https://morlanalejo12-dev.github.io/blender-cinema-forge/)

[![CALVING at four seconds. A geometric Blender preview and the generated film show a kayaker beside a glacier. Select the image to watch the 15-second comparison.](docs/media/social.png)](showcase/calving/before-after.mp4)

**CALVING** follows a kayak along a glacier in one continuous shot. The full video plays the Blender preview and the Seedance result together. The [production notes](showcase/README.md#calving) describe the camera, timing and three image references.

## One command

After [installing Blender, Python and FFmpeg](INSTALL.md), run this from the repository root. The example uses the built-in placeholder.

```shell
python .claude/skills/blender-cinema/scripts/forge.py --subject "a ceramic vase" --move orbit --model kling --engine eevee --out packs/S010
```

Open `packs/S010/README.md` for the upload instructions. The folder contains the rendered plates, a mask, prompts and the settings for the model you selected. To frame your own asset, add `--subject-file` followed by the path to your model. On systems where Python is called `python3` or `py`, use that command.

For a sequence, pass `--shots shotlist.json` and `--out packs`. Forge writes a separate folder for each entry in the [shot list](.claude/skills/blender-cinema/assets/shotlist.schema.json). In Claude Code, invoke `/blender-cinema` and describe the shot.

## What you can direct

- **Framing.** Import a 3D asset or use a placeholder. The framing solver positions the subject, and the mask marks it for the video model.
- **Movement.** Choose a move such as an orbit, dolly or crane. Each pack uses a preset, a start/end pair or a guide clip to communicate the move.
- **Depth and camera data.** A reference pack can include a grayscale guide, a depth pass, a mask and per-frame camera data in Blender and OpenCV coordinates.
- **Plate checks.** Before packing, Forge checks levels, clipping, aspect and composition margins. You can inspect the renders locally before uploading them to a video service.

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

These shell commands run the stages separately with the built-in subject.

```bash
S=.claude/skills/blender-cinema
python3 $S/scripts/intake.py --out brief.json --subject "a ceramic vase" --purpose packshot
python3 $S/scripts/build_scene.py --archetype product_void --brief brief.json --out scene.blend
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

## Working with a video model

Use the clean plates as visual references. Add grain, bloom or a vignette to the finished footage. In this release, you upload the files to the service you choose. The renderer runs locally.

The Blender preview records the intended move. The generated result can diverge from it. Some moves, including `fpv`, `bullet_time`, `pov` and `parallax_slide`, are supplied through a preset or prompt. The Kling mapping uses `camera_control` for truck and crane. For a recognizable face or product, bring its model or an image reference.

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

The project page uses Barlow Condensed, distributed under the [SIL Open Font License](docs/media/barlow-license.txt).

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
