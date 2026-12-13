# Forge documentation

| I want to… | Start here |
| --- | --- |
| Install Blender, Python and FFmpeg | [Installation](../INSTALL.md) · [Version compatibility](../COMPAT.md) |
| Render and inspect my first reference frame | [First-shot tutorial](../TUTORIAL.md) |
| Choose framing, lighting or a camera move | [Shot recipes](../.claude/skills/blender-cinema/cookbook/) · [Camera moves](../.claude/skills/blender-cinema/references/camera-moves.md) |
| Compare two orbits before rendering the pack | [Tutorial: two camera options](../TUTORIAL.md#two-camera-options-for-one-orbit) · [Jar example](../examples/jar/README.md) |
| See worked examples, or test a video model against Forge | [Examples](../examples/README.md) · [A/B protocol](../examples/ab/PROTOCOL.md) |
| Choose upload inputs for a video model | [Model guide](../.claude/skills/blender-cinema/references/video-models.md) · [Preset library](../.claude/skills/blender-cinema/presets/README.md) |
| Prepare a sequence | [Example shot list](../examples/shotlist.example.json) · [Shot list schema](../.claude/skills/blender-cinema/assets/shotlist.schema.json) |
| Run Forge as a skill | [Skill entry point](../.claude/skills/blender-cinema/SKILL.md) · [Installation prompt](../prompts/) |
| Understand the pipeline | [Architecture](ARCHITECTURE.md) · [Reference library](../.claude/skills/blender-cinema/references/) |

## Run individual stages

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

## Script reference

Paths below are relative to the [skill directory](../.claude/skills/blender-cinema/).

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
| `scripts/options.py` | Camera options for `forge.py --options` / `--choose`: finds the subject's front, previews each orbit, measures how much of the label faces the camera, fingerprints the camera path |
| `scripts/manifest.py` | `shot.json`: what was asked and the sha256 of every file; `--verify` checks a pack |
| `scripts/compare.py` | A final video against the approved shot: pass, deviates or indeterminate |
| `scripts/ab.py` | A/B trial of the native flow against Forge: blind copies and the report |
| `scripts/framing.py` | Distance for a framing, FOV, dolly zoom, pan speed limit |
| `SKILL.md` + `references/` | Twelve phases, four gates; intake, camera moves, perspective, video models, MCP backends |
| `scripts/selfcheck.sh` | Every path above end to end, plus the film colour paths; runs in CI on Blender 4.2, 4.5 and 5.2 |
| `scripts/render_sequence.py` · `encode_delivery.py` | Optional, for a finished film only: DPX master, ProRes, H.264 |

## Project

[Changes](../CHANGELOG.md) · [Roadmap](../ROADMAP.md) · [Contributing](../CONTRIBUTING.md) · [Code of conduct](../CODE_OF_CONDUCT.md) · [Security](../SECURITY.md)

## Credits

The project page uses Barlow Condensed, distributed under the [SIL Open Font License](media/barlow-license.txt).

Scenes and materials are procedural. External assets only CC0 (Poly Haven, ambientCG, Poly Pizza,
Kenney) or CC-BY with automatic attribution in `CREDITS.md`. Third-party tools: Blender (GPL), ffmpeg (LGPL/GPL), `mcp-for-blender`
(GPL-3.0-or-later from 2.4.0, MIT up to 2.3.4), the official Blender Lab MCP (GPL-3.0). Pan-speed rule
from RED Digital Cinema, cited in `camera-moves.md`. Kling field names from the ComfyUI and AI SDK
docs, cited in `presets/models.json`. See
[`assets-and-licensing.md`](../.claude/skills/blender-cinema/references/assets-and-licensing.md).

Blender and Higgsfield names and logos in the showcase videos are trademarks of their owners,
used only to say which tools each video was made with.

MIT. The MCP add-on (`mcp-for-blender`) is third-party and not affiliated with the Blender Foundation.
