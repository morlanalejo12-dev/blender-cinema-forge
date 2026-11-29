# Blender Cinema Forge

> Video models don't fail at motion. They fail at what they can't read. This skill renders Blender
> scenes built to be animated: clean silhouettes, three depth layers, margin where the camera moves.
> You get a start plate, a mask, and a prompt pack. The model does the rest.

[![CI](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Blender](https://img.shields.io/badge/blender-4.2%2B%20%C2%B7%20tested%204.2%2C%204.5%2C%205.2-orange)](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/smoke-render.yml)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)](CONTRIBUTING.md)

A Claude Code skill for image-to-video (Higgsfield and similar). The GIF below is a source render, not
the model's output.

![Source render: a glass bottle turning on a black plinth, Cycles](docs/media/demo.gif)

## The problem

- An image-to-video model amplifies whatever the plate carries: grain, crushed blacks, busy textures, dirty edges.
- Ask an agent for "a 3D render" and you get a half-built `.blend` with no definition of done.
- Nobody checks the plate before it is uploaded: aspect, levels and margin for the move show up too late.

## How it works

1. **Intake.** Six questions, each with a default; the skill never asks what you already said.
2. **Scene.** A minimal scene per archetype: a hard budget, flat albedo, background, midground and subject
   at least 0.25 apart in value. Over budget, the build fails.
3. **Plate.** A neutral 16-bit start plate (AgX, no grain or bloom) and a subject mask, linted for aspect,
   levels and margin.
4. **Pack.** Plate, mask, prompt, a preset verified against the Higgsfield gallery, a negative prompt.
   Never two moves: if the plate carries the camera move, the preset holds.

## Quickstart

```bash
S=.claude/skills/blender-cinema
python3 $S/scripts/intake.py --out brief.json --subject "a ceramic vase" --purpose packshot
python3 $S/scripts/build_scene.py --archetype product_void --brief brief.json --out scene.blend
blender -b scene.blend -P $S/scripts/still.py -- --out packs/S010 --shot S010 --mask
python3 $S/scripts/pack_shot.py --dir packs/S010 --move static --subject "a ceramic vase"
```

Or in Claude Code: `/blender-cinema` and say what you want. Setup: [`INSTALL.md`](INSTALL.md).

## What's included

| Piece | What it does |
| --- | --- |
| `scripts/intake.py` | Six-question interview with defaults; writes a validated `brief.json` |
| `scripts/build_scene.py` | Five archetypes, simple by default, hard object/material/light budgets |
| `scripts/still.py` | Start plate (`plate`, `clay`, `control`), video aspects, start/end pair, `--mask` |
| `scripts/plate_lint.py` | Plate QC with `plate`/`clay`/`packshot` profiles: aspect, centre levels, clipping, margin |
| `scripts/pack_shot.py` | Upload pack: plate, mask, prompt, preset, negative, README |
| `presets/higgsfield_map.json` | Move → Higgsfield Camera Controls preset, 16 names verified (2026-11-28) |
| `scripts/framing.py` | Distance for a framing, FOV, dolly zoom, pan speed limit |
| `SKILL.md` + `references/` | Twelve phases, four gates; intake, camera moves, perspective, MCP backends |
| `scripts/selfcheck.sh` | Intake, five scenes, plates, masks, lint, pack and the film colour paths |
| `scripts/render_sequence.py` · `encode_delivery.py` | Optional, for a finished film only: DPX master, ProRes, H.264 |

## Tutorial

[`TUTORIAL.md`](TUTORIAL.md): from zero to an uploadable start plate in eight steps, each with the exact
command and what you should see.

## Why plates and not finished renders

1. The video model makes the motion; a baked move plus a preset is two moves fighting.
2. Grain, bloom and vignette get amplified or boil; they belong after the model, not before.
3. A model separates layers by value: three clear layers beat a detailed, busy scene.
4. A plate costs minutes on a laptop CPU; a 96-frame film costs an hour and a half.
5. A plate can be linted before upload; a bad generation can only be regenerated.

## What it does not do (yet)

- No rigging, sculpting, retopology, UVs or engine export. For that, use a general pack such as `cc-blender-skill`.
- Human faces from primitives come out abstract: import a model.
- No render farm: 4K on a CPU takes as long as it takes.
- Tested in CI with Blender 4.2.22, 4.5.3 and 5.2.2; other versions are untested.
- The EXR path uses a Hable tonemap, not AgX. Only PNG and DPX carry real AgX.
- Preset names were verified on one date; galleries change.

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
Blender's built-in font. Third-party tools: Blender (GPL), ffmpeg (LGPL/GPL), `mcp-for-blender` (GPL-3.0-or-later from 2.4.0, MIT up to 2.3.4),
the official Blender Lab MCP (GPL-3.0). Pan-speed rule from RED Digital Cinema, cited in
`camera-moves.md`. See
[`assets-and-licensing.md`](.claude/skills/blender-cinema/references/assets-and-licensing.md).

## License

MIT. The MCP add-on (`mcp-for-blender`) is third-party and not affiliated with the Blender Foundation.
