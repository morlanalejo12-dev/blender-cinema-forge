# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Semver.

## [Unreleased]

## [1.7.0] - 2026-11-30

### Added

- Blockout → Seedance pipeline (`references/seedance-workflow.md`, SKILL.md gates W1–W4):
  - `camrig.py`: camera beats anchored to moving subjects, eased relative to them, view direction
    slerped between targets; `bake()` for one shot, `cuts()` for several cameras.
  - `blockkit.py`: proxies, walking, falls, lattice towers, smoke billows, trails, cloud layers,
    bounded mist, scatter, sky colour over time.
  - `camcheck.py`: collisions, whip turns, roll and subject in frame, frame by frame; cuts from
    timeline markers, `--ignore`, several subjects, `--allow-turn`.
  - `previz.py`: Eevee blockout render, first-frame PNG, contact sheet every 0.5 s, stops on a black
    frame; `--plan` paints a colour-ID cast (`cast.py`).
  - `kit.py`: one `project.json` → GUION.md, PROMPTS.md (Seedance prompt in the blockout structure),
    COWORK.md and the kit zip.
  - `breakdown.py`: the social cut with the result, the blockout and the references.
  - `examples/blockouts/`: CALVING (15 s, one shot), ASCENT (30 s, one shot), RETAKE (30 s, cuts).
- Logo, wordmark and social preview in `assets/`.
- `BCF_NO_GPU=1`: guide and previz render with Cycles on machines without OpenGL.
- `forge.py --scene my.blend --subject-prefix NAME`: forge your own scene instead of a built one. The
  move, plates and pack run on a copy. With the MCP, the skill saves a copy of the live scene
  (`save_as_mainfile(copy=True)`, the open file is untouched) and forges that. Works with `--shots`.
- `reference` packs write `seedance.json`, a Seedance 2.5 reference-to-video request for Higgsfield
  (fields from docs.higgsfield.ai, read 2026-11-30): the baked Blender move is the motion reference,
  a photoreal first frame the look reference. The README warns when the guide is shorter than 4 s.
- CI: a Windows job runs the whole selfcheck with Blender 5.2.2 off PATH (found through `$BLENDER`).
- CI: the Blender tarball and its official checksum are cached per version and fall back to
  blender.org's official mirrors on a 403; the checksum is verified on every run.

### Fixed

- `selfcheck.sh` runs on Windows (Git Bash): it finds Python 3.10+ as `python3`, `python` or `py`,
  finds Blender through `blenderbin.py`, and hands native tools `C:/` paths.
- `python3 blenderbin.py` exits 1 with the install hint when Blender is missing (it printed the hint
  with exit 0).
- SKILL.md: the forge example had a literal `\n` instead of a line break.
- INSTALL.md: measured render times. The 1.6.0 Cycles settings (capped bounces, threshold 0.02) gave
  no measurable speed-up on CPU (157–178 s per 1080×1920 plate either way); Eevee took 7 s.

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
