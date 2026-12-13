<p align="center">
  <img src="assets/logo-wordmark.svg" alt="cinema·forge: Blender blockout to AI video" width="640">
</p>

# Blender Cinema Forge

[![CI](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Blender](https://img.shields.io/badge/blender-4.2%2B%20%C2%B7%20tested%204.2%2C%204.5%2C%205.2-orange)](https://github.com/morlanalejo12-dev/blender-cinema-forge/actions/workflows/smoke-render.yml)

Python scripts that build a Blender scene for one shot, bake the camera move, render the plates
and write an upload pack for an image-to-video or reference-to-video model: Seedance, Higgsfield,
Kling or any other. The pack is linted before you spend a credit.

Choose a shot by camera intent in the [visual reference catalog](examples/README.md).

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

## Quickstart

You need Python 3.10+, Blender 4.2+ and ffmpeg. `doctor.py --install` checks them and prints
the official install command for anything missing ([`INSTALL.md`](INSTALL.md)).

```bash
S=.claude/skills/blender-cinema/scripts
python3 $S/doctor.py
python3 $S/forge.py --subject "a glass perfume bottle" --move orbit --model kling --out packs/S010
python3 $S/submit.py packs/S010
```

`packs/S010/` then holds the start and end plates, the subject mask, `prompt.txt`,
`negative.txt`, `kling.json` and `submit.md` with what to upload where. Add
`--subject-file bottle.glb` to use your own model instead of the placeholder. On Windows, use
`py` or `python` instead of `python3`.

Every flag is in `forge.py --help` and [`docs/CLI.md`](docs/CLI.md). Render times on a laptop
CPU are measured in [`INSTALL.md`](INSTALL.md).

Check a final video against the approved shot, or try it without Blender, an account or credits:

```bash
python3 $S/demo_compare.py --out demo
python3 $S/compare.py --plan packs/S010 --video final.mp4 --out report
```

The report says where the cut or the subject moved, and says "indeterminate" when the image does not
let it measure. [Example report](examples/compare/report.json) and [A/B protocol](examples/ab/PROTOCOL.md). It does not recover the 3D camera path.

A whole short or trailer: `forge.py --shots shotlist.json --model higgsfield --out packs` writes one
pack per shot (`packs/S010`, `packs/S020`, ...) from a [shot list](.claude/skills/blender-cinema/assets/shotlist.schema.json).

## What forge does

`forge.py` runs six scripts in order and stops at the first one that fails: `intake.py`,
`build_scene.py`, `move.py`, `still.py`, `guide.py` and `pack_shot.py`. Each one also runs alone
([`docs/CLI.md`](docs/CLI.md)).

- The camera move is baked on every frame (`move.py`, 14 moves, tested in `tests/test_forge.py`).
  Start and end plates match it.
- **Never two moves.** The pack picks one carrier for the camera: a preset, the start/end pair
  or a guide clip. The prompt does not describe a move the files already carry
  (`tests/test_plates.py::test_never_two_moves`).
- Your model (`.glb .gltf .obj .fbx .stl .ply .usd*`) is scaled, placed and framed by a solver
  (`framing.py`, `tests/test_framing.py`).
- `plate_lint.py` fails plates with crushed blacks, clipping, a wrong aspect or no margin for the
  move (`tests/test_plates.py`).
- Sets have hard budgets and three depth layers at least 0.25 apart in value; over budget, the
  build fails (`budget.py`, `tests/test_intake_budget.py`).
- Reference packs carry `camera.json` per frame in Blender and OpenCV conventions
  (`guide.py`, `tests/test_forge.py::test_opencv_convention`).

| `--model` | Camera carried by | You upload |
| --- | --- | --- |
| `higgsfield` | a Camera Controls preset (16 names, checked weekly by `verify_presets.py`) | start plate + `preset.txt` |
| `kling` | the start/end pair (`image_tail`), or `camera_control` for truck and crane | plates + `kling.json` fields |
| `generic` | the start/end pair, or the prompt | plates + prompt |
| `reference` | a grey guide clip (+ depth, mask, `camera.json`) | start plate + `guide.mp4` |

Model fields come only from public docs, each with its source and date, in
[`presets/models.json`](.claude/skills/blender-cinema/presets/models.json). The rules behind each
pack: [`video-models.md`](.claude/skills/blender-cinema/references/video-models.md).

## Sending the pack

`submit.py <pack>` lints the plates again and writes `submit.md` with the request for the pack's
model. The Seedance 2.5 call on the Higgsfield API is the only one with a public endpoint, so it
is the only one with a curl and `--api`. `collect.py` brings the clip back next to the pack and
makes a contact sheet.

## Two ways to run it

1. The CLI above, on its own.
2. As an installed skill: [`SKILL.md`](.claude/skills/blender-cinema/SKILL.md) runs the same
   scripts with approval gates. With the Blender MCP connected, it can forge a copy of the scene
   open in Blender (`forge.py --scene`), leaving your file untouched.

## Blockout to Seedance

For longer shots with characters, Blender carries the camera, staging and timing and Seedance
2.5 paints the look. `camrig.py` keys the camera on beats anchored to moving subjects,
`camcheck.py` checks collisions, whip turns, roll and framing frame by frame, `previz.py` renders
the blockout and `kit.py` writes the reference-sheet prompts and the Seedance prompt from one
`project.json`. The method: [`seedance-workflow.md`](.claude/skills/blender-cinema/references/seedance-workflow.md).

| CALVING · 15 s · one shot | ASCENT · 30 s · one shot |
| --- | --- |
| ![CALVING blockout](docs/media/calving_blockout.jpg) | ![ASCENT blockout](docs/media/ascent_blockout.jpg) |
| **RETAKE · 30 s · seven shots** | **FLOODLINE · 30 s · ten shots, 21:9** |
| ![RETAKE blockout](docs/media/retake_blockout.jpg) | ![FLOODLINE blockout](docs/media/floodline_blockout.jpg) |

Contact sheets, one frame every half second. Scenes in [`examples/blockouts/`](examples/blockouts/).

```bash
blender -b --factory-startup -P examples/blockouts/calving.py -- --out calving.blend
blender -b calving.blend -P $S/camcheck.py -- --subject PADDLER
blender -b calving.blend -P $S/previz.py -- --out previz/previz.mp4
python3 $S/kit.py examples/blockouts/calving.json --zip
```

## Measured comparison (pending)

The corridor compares two input focal lengths at fixed settings. The bottle and lighthouse compare complete workflows. The packs and the exact requests are in
[`examples/results/`](examples/results/README.md). The generations need credits and have not
been run yet, so the verdict column is empty on purpose.

| subject | model | with pack | control | verdict |
| --- | --- | --- | --- | --- |
| ![bottle start plate](examples/results/bottle/plate.jpg) | Seedance 2.5 reference-to-video | TODO(human) | TODO(human) | TODO(human) |
| ![lighthouse start plate](examples/results/lighthouse/plate.jpg) | Kling image-to-video, pro | TODO(human) | TODO(human) | TODO(human) |
| ![corridor start plate](examples/results/corridor/plate.jpg) | Higgsfield Camera Controls | TODO(human) | TODO(human) | TODO(human) |

## Limits

- It does not upload anything unless you run `submit.py --api` with your own key.
- No rigging, sculpting, retopology, UVs or engine export.
- `fpv`, `bullet_time`, `pov` and `parallax_slide` are not baked; they stay presets or prompt text.
- Kling `camera_control` is mapped only for truck and crane. Public docs disagree on pan, tilt and zoom.
- Faces from primitives are abstract. Bring a head mesh: [`faces.md`](.claude/skills/blender-cinema/references/faces.md).
- CI runs Blender 4.2.22, 4.5.3 and 5.2.2 (`.github/workflows/smoke-render.yml`). Other versions are untested.

Per-version detail in [`COMPAT.md`](COMPAT.md).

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

[`docs/CLI.md`](docs/CLI.md) · [`SKILL.md`](.claude/skills/blender-cinema/SKILL.md) ·
[`references/`](.claude/skills/blender-cinema/references/) ·
[`cookbook/`](.claude/skills/blender-cinema/cookbook/) ·
[`presets/`](.claude/skills/blender-cinema/presets/README.md) · [`TUTORIAL`](TUTORIAL.md) ·
[`ARCHITECTURE`](docs/ARCHITECTURE.md) · [`STYLE`](docs/STYLE.md) · [`CONTRIBUTING`](CONTRIBUTING.md) ·
[`SECURITY`](SECURITY.md) · [`CHANGELOG`](CHANGELOG.md)

## Credits

Scenes and materials are procedural. External assets are CC0 only (Poly Haven, ambientCG, Poly
Pizza, Kenney) or CC-BY with attribution written to `CREDITS.md`. Third-party tools: Blender
(GPL), ffmpeg (LGPL/GPL), `mcp-for-blender` (GPL-3.0-or-later from 2.4.0, MIT up to 2.3.4), the
official Blender Lab MCP (GPL-3.0). The pan-speed rule is from RED Digital Cinema, cited in
`camera-moves.md`. See [`assets-and-licensing.md`](.claude/skills/blender-cinema/references/assets-and-licensing.md).

## License

MIT. `mcp-for-blender` is third-party and not affiliated with the Blender Foundation.

Blender and Higgsfield names and logos in the showcase videos are trademarks of their owners,
used only to say which tools each video was made with.
