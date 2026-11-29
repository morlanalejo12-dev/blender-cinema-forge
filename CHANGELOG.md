# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Semver.

## [Unreleased]

## [1.4.0] - 2026-11-29

### Added

- `scripts/intake.py` and `references/intake.md`: a six-question interview with defaults that writes
  `brief.json`, validated against `assets/brief.schema.json`; `--from-flags` for automation.
- `scripts/build_scene.py` and `scripts/budget.py`: five archetypes (`product_void`, `portrait_stage`,
  `interior_corridor`, `landscape_layer`, `abstract_loop`), simple by default, with hard object,
  material and light budgets, flat albedo and ≥ 0.25 value contrast between depth layers.
- `still.py --mask`: the subject (`SUBJECT*`) white on black; `pack_shot.py` ships it.
- Tests for intake, budgets and palettes; selfcheck builds all five archetypes, renders a plate and a
  mask for each and lints them.

### Changed

- The repository is in en-US. File names, commands and format terms are unchanged.
- README rewritten around readability for video models.
- `SKILL.md`: Phase 1 is the intake, Phase 3 the simple scene, Phase 12 the pack with a mask.

## [1.2.1] - 2026-11-28

### Fixed

- `plate_lint.py` measures levels on the central 70% × 70% and clipping on the whole frame; profiles
  `plate`, `clay` and `packshot`. An intentional black background no longer gives a false negative.
- `product_turntable`: floor, plinth and back light raised so the plate passes `packshot`.

### Changed

- `presets/higgsfield_map.json`: 16 names verified on higgsfield.ai/camera-controls with source,
  library and date; `POV` becomes `Object POV`; `parallax_slide` is `prompt_only`; never-two-moves rule.
- `pack_shot.py --profile`. Gallery with clay plate, neutral plate and graded result.

## [1.2.0] - 2026-11-28

### Added

- `scripts/still.py`: keyframe plates `plate`, `clay` and `control`, video aspects, start/end pair, `still.json`.
- `scripts/plate_lint.py`: plate QC with ffmpeg (aspect, long edge, levels, contrast, margin).
- `scripts/pack_shot.py`: image-to-video pack with prompt, preset, negative and README.
- `presets/higgsfield_map.json` and `references/higgsfield.md`.
- Selfcheck: a clay 16:9 plate, plate_lint and pack_shot.

### Changed

- The default deliverable is a plate, not a film.

## [1.1.0] - 2026-11-28

### Added

- `references/camera-moves.md` and `references/forced-perspective.md` with craft rules and the math.
- `scripts/framing.py`: framing solver, FOV and dolly zoom, with exact tests.
- Documented support for the official Blender Lab MCP next to ahujasid's.
- `apply_preset.py --subject/--fill` uses the solver; `doctor.py` reports `BLENDER_MCP_BACKEND`.

### Changed

- README: an honest limits section and a link to COMPAT.

## [1.0.2] - 2026-11-27

### Fixed

- Correct EXR layer (`ViewLayer.Combined`) and a colour chain with declared input.
- Contact sheet `pix_fmt`; `validate_scene.py` rewritten.

### Added

- DPX 10-bit master with AgX baked.
- `plan.py`, presets, templates, cookbook, tutorial, selfcheck of every colour path.
