# Changelog

Release notes, newest first. Versions follow semver.

## Unreleased

A pack used to stop at the upload, and nothing showed that it beat a plain image. `submit.py`
now turns a pack into the exact request for its model; the Seedance 2.5 call on the Higgsfield
API is the only documented one, so it is the only one that can be sent with `--api`.
`collect.py` brings the clip back and builds a row of `examples/results/`, where three A/B
packs (product, landscape, interior) wait for their generations.

The Higgsfield preset names are copied by hand from a public page. `verify_presets.py` checks
them against that page; CI runs it weekly, and forge warns when the map is over 60 days old.

The CLI is the documented path (`docs/CLI.md`, `forge.py --help`), and the skill is one of two
ways to run it. `references/faces.md` says how to get a face that holds; a metaball head was
tried for `portrait_stage` and dropped because it read as a caricature.

`camrig.bake()` now keys every frame. With the old default of every second frame, the frames in
between were Bezier guesses, and a camera riding a helicopter at 50 m/s drifted into its cabin.
`camrig.path()` and `blockkit.drive()` key the subject and anchor the camera from the same
function, so both agree on every frame. FLOODLINE, a 30 s, ten-shot 21:9 trailer built with them,
joins the examples.

### Added

- `showcase/`: four before/after videos made with the skill (CALVING, ASCENT, RETAKE, FLOODLINE), each
  with the final video above its Blender previz, a GIF preview, a poster and the Higgsfield credits
  of the generations used.
- README "Made with the skill" grid and Showcase table; new social card from a before/after frame.

- `compare.py`: compares a final video with the approved shot (rate, length, aspect, cuts, subject
  position) and says pass, deviates or indeterminate; `demo_compare.py` is a local demo.
- `shot.json` and `sequence.json` (`manifest.py`), `guide_check.py`, and `ab.py` with its protocol.
- `forge.py`: `--frames`, `--fps`, `--lens`, `--samples`, `--subject-motion`, `--denoise`, `--override`.
- `subject_turntable` and `camera_turntable`.
- `tests/test_blender_control.py`, run with `BCF_BLENDER_TESTS=1`.

### Changed

- `SKILL.md` leads with the blockout to Seedance route and adds a review gate (W5). Plates and packs moved
  to `references/plates.md`, finished films to `references/film.md`.
- `turntable` is refused by `forge.py` and `pack_shot.py` as ambiguous; `move.py` still bakes it.
- An unsupported `--carry` fails before rendering.
- Pinned versions: blender MCP server, ruff and pytest in CI.

### Fixed

- Per-shot options of a shot list (carry, keep, target, lens, samples, engine, fps) reach the files.
- Reruns in the same folder no longer mix files of two profiles or lose files the operator edited.
- Fractional frame rates survive scene, guide, encode and QC.
- `--denoise off` renders Cycles plates on a Blender built without OpenImageDenoise.
- `fetch_asset.py` checks size and md5 and only talks to the official hosts.

### Removed

- `gallery/` and the old renders in `docs/media/` (`demo.gif`, `forge.jpg`, `hero.png`), replaced by
  the showcase.

## 1.7.0, 2026-11-30

This release adds a second route for shots with characters: a Blender blockout carries camera,
staging and timing, and Seedance 2.5 paints the look. `camrig.py` keys the camera on beats
anchored to moving subjects, easing relative to them so it never lags. `camcheck.py` reads the
camera frame by frame for collisions, whip turns, roll and framing, cut by cut. `previz.py`
renders the blockout with a contact sheet and stops on a black frame. `kit.py` writes the
script, the reference-sheet prompts and the Seedance prompt from one `project.json`. Three
example blockouts ship in `examples/blockouts/`.

`forge.py --scene` forges your own `.blend`, or a copy of the scene open in Blender through the
MCP. Reference packs write `seedance.json` with fields read on docs.higgsfield.ai.

The selfcheck now runs on Windows, and CI has a Windows job. Workbench and Eevee need OpenGL,
which Windows runners lack, so `BCF_NO_GPU=1` switches those renders to Cycles. Blender
downloads in CI are cached and fall back to official mirrors on a 403, with the checksum checked
every run.

Measured render times went into INSTALL.md. The Cycles settings from 1.6.0 gave no measurable
speed-up on a laptop CPU (157 to 178 s per 1080×1920 plate either way); Eevee took 7 s.

## 1.6.0, 2026-11-29

`forge.py --shots` writes one pack per shot from a shot list, and a failed shot no longer stops
the rest. Blender no longer has to be on PATH: `blenderbin.py` looks in `$BLENDER` and the usual
install folders. `rack_focus` joins the baked moves, `--engine eevee` renders a plate in seconds
on any GPU, and `doctor.py --install` offers the official install command for each missing tool.

Vertical frames were wrong: the framing solver assumed a 36 mm wide sensor, but with Blender's
AUTO fit the 36 mm spans the height, which put the camera inside the subject.

## 1.5.0, 2026-11-29

One command, `forge.py`, goes from an idea or a model file to a checked pack, and stops at the
first failing step. Your own model replaces the placeholder subject. Twelve camera moves are
baked on every frame under the HFOV/7 judder limit, and `guide.py` renders a grey guide clip
with depth, mask and per-frame camera data for reference-to-video models. Packs exist for
Higgsfield, Kling, generic image-to-video and reference models, with Kling fields taken only
from public docs.

The licence of `mcp-for-blender` was listed as MIT; it is GPL-3.0-or-later from 2.4.0.

## 1.4.0, 2026-11-29

An intake interview writes `brief.json`, and five scene archetypes build minimal sets with hard
budgets and at least 0.25 of value contrast between depth layers, so a model can separate them.
`still.py --mask` ships the subject mask. The repository moved to English.

## 1.2.1, 2026-11-28

`plate_lint.py` measured levels on the whole frame, so an intentional black background failed.
It now measures levels on the central 70% and clipping on the whole frame, with profiles for
plates, clay and packshots. The Higgsfield preset map holds 16 names verified on the public
page, with source and date.

## 1.2.0, 2026-11-28

The default deliverable became a plate for image-to-video instead of a finished film:
`still.py` renders keyframe plates, `plate_lint.py` checks them and `pack_shot.py` writes the
upload pack.

## 1.1.0, 2026-11-28

Camera craft and a framing solver with exact tests, and support for the official Blender Lab
MCP next to ahujasid's.

## 1.0.2, 2026-11-27

The EXR layer name and the colour chain were wrong; both were fixed, and a DPX 10-bit master
with AgX baked was added.
