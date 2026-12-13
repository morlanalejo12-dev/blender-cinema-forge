# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Semver.

## [Unreleased]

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
- Camera options: `forge.py --options` previews a short and a wide orbit of the same shot (same start,
  lens, length, light and subject) on one sheet, captioned with each real angle and direction, and
  measures how much of the label faces the camera; `forge.py --choose A` packs that option's camera,
  checked frame by frame, and saves the choice (`options.py`). The front comes from label materials,
  a `FRONT` empty in the model file or `--front`; without one, an orientation sheet.
- `examples/jar/`: a demo jar with a label on one side, its comparison sheet and pack.
- `examples/README.md` (catalog) and `examples/ab/cases.md`: jar orbit, corridor advance and lighthouse
  ascent as A/B cases, provider results pending.
- `ab.py`: optional `camera` and `deformation` columns, reported apart from approval and cost.
- `intake.py`: purpose `interior` (`interior_corridor`).

### Changed

- `turntable` is refused by `forge.py` and `pack_shot.py` as ambiguous; `move.py` still bakes it.
- An unsupported `--carry` fails before rendering.
- `kling.json` names the end plate file in `image_tail`; the pack README says which file goes where.
- Option flags (`--arcs`, `--keep-visible`, `--front`, `--direction`) without `--options` stop with a
  message instead of being ignored.
- Pinned versions: blender MCP server, uv in the Dockerfile (with sha256), ruff and pytest in CI.

### Fixed

- Per-shot options of a shot list (carry, keep, target, lens, samples, engine, fps) reach the files.
- Reruns in the same folder no longer mix files of two profiles or lose files the operator edited.
- Fractional frame rates survive scene, guide, encode and QC.
- `--denoise off` renders Cycles plates on a Blender built without OpenImageDenoise.
- `fetch_asset.py` checks size and md5 and only talks to the official hosts.

### Removed

- `gallery/` and the old renders in `docs/media/` (`demo.gif`, `forge.jpg`, `hero.png`), replaced by
  the showcase.

## [1.6.0] - 2026-11-29

### Added

- `forge.py --shots shotlist.json`: one pack per shot (`--out/<id>`), each shot's move, length, aspect,
  subject, model and file from the shot list; a failed shot is reported and the rest still run.
- Blender is found without PATH: `$BLENDER`, PATH, then the usual install folders, newest first
  (`scripts/blenderbin.py`); every launcher and `doctor.py` use it.
- `move.py rack_focus`: the camera holds, the focus pulls from 3x the subject distance to the subject.
- `preview.jpg` adds the middle frame of the guide and depth clips.
- `doctor.py` prints the official install command for every missing tool and `--install` offers to
  install each one (winget, Homebrew, apt/snap, astral.sh); it also probes the GPUs Cycles can use.
  `uv` is now a warning, not a blocker: only the live MCP backend needs it.
- `--engine eevee` on `still.py` and `forge.py`: a plate in seconds on any GPU, integrated included.
  Cycles plates use adaptive sampling, the denoiser and capped bounces; masks render with 16 samples
  and no bounces (only alpha matters).

### Fixed

- Vertical frames (9:16, 4:5): the framing solver and the judder limit assumed a 36 mm wide sensor;
  with Blender's AUTO fit the 36 mm spans the height, so the camera ended up inside the subject.

## [1.5.0] - 2026-11-29

### Added

- `scripts/forge.py`: one command from an idea or a model file to a checked pack (intake, scene, move,
  plates, guide, pack); stops at the first failing step with its message.
- `build_scene.py --subject-file`: your model (`.glb .gltf .obj .fbx .stl .ply .usd*`) replaces the
  placeholder subject, joined, scaled, placed and framed; the framing solver now also fits the width.
- `scripts/move.py`: twelve baked camera moves, every frame keyed, eased, with the HFOV/7 judder limit;
  the move travels to `still.json` and `pack_shot.py`.
- `scripts/guide.py`: grey guide clip, depth clip, mask clip and per-frame `camera.json` (Blender and
  OpenCV conventions, pixel intrinsics) for reference-to-video and camera-conditioned models.
- `pack_shot.py --model higgsfield|kling|generic|reference`; `presets/models.json` with documented Kling
  fields only, each with its source and date. `--move` defaults to the baked move.
- `references/video-models.md`; tests for the move math, camera conventions, packs and routing;
  selfcheck runs forge for all four packs with an imported model.

### Fixed

- `mcp-for-blender` is GPL-3.0-or-later from 2.4.0 (MIT up to 2.3.4); README and `mcp-backends.md` said MIT.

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
