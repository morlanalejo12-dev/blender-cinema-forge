# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Semver.

## [Unreleased]

## [1.8.0] - 2026-12-03

### Added

- **Physical motion** (`motion.py`, `animate.py`, `references/motion.md`): vehicle, drone and
  object rigs with top speed, acceleration, braking and lateral limits (speed in a curve
  ≤ √(a_lat/κ)), scaled to the subject's size. Five paths laid out from the camera and the subject's
  mark (pass_by, approach, depart, s_curve, flyover) or your waypoints. Wheels roll by distance and
  the front ones steer; the body pitches and rolls; a drone tilts along its thrust and its props
  spin with the throttle. Camera keep, track or chase on a critically damped spring, with a seeded
  shake (tripod, handheld, shoulder, vehicle). Every frame keyed.
- **Sound from the motion** (`sound.py`): engine, props or air pitched by throttle and speed,
  Doppler from the radial speed, level and air absorption from the distance, equal-power pan, a
  whoosh at the closest approach, an ambience bed; your CC0 loops with `--engine`/`--ambience`;
  two-pass loudnorm to −14 LUFS, true peak ≤ −1 dBTP; `--mux` puts it on a clip. A model car is
  heard at real scale.
- Director **`animate` stage** (optional, between build and deliver): calm, normal and aggressive
  variants, each with a grey preview clip and its sound and a frame at the closest approach on the
  sheet. After the pick `deliver` defaults to a reference pack of the baked motion; `deliver --film`
  renders the animation and encodes it with the sound.
- `forge.py --move baked --scene`: packs a scene that is already keyed (no move added, the pair or
  guide comes from its frames, the prompt keeps the timing); warns when the subject is out of the
  start plate.

### Changed

- Importing a model keeps the parts named `*wheel*` and `*prop*` apart (as `SUBJECT_*`) so they can
  be animated; the rest is still joined into `SUBJECT`.

## [1.7.0] - 2026-12-03

### Added

- **Director mode** (`director.py`, `references/director.md`): a shot built in stages, reference →
  blockout → looks → build → deliver, with a contact sheet and a critic score per candidate and a
  pick with its reason at every gate (`project.py`, `project.json`). `skip` and `pivot` are
  recorded; re-running a stage clears later picks.
- `blockout.py`: four compositions in grey (as built, low wide on the left third, tele with negative
  space on the right third, high three-quarter), solved by the framing solver, never under the floor.
- `lookdev.py` and eight looks in `presets/lookdev/` (high key, low key rim, golden hour, blue hour,
  sodium night, overcast, backlit haze, neon split): a camera-relative light rig sized to the
  subject, a world and fog with a scale-independent optical depth. `--suggest` matches the brief in
  English or Spanish and the reference, then picks the most different looks and a wild card.
- `critic.py` + `imgstats.py`: a generic score from six measurements (tonal range, midtones,
  separation, modelling, colour idea, placement), a reference match (palette Delta E, value
  histogram, warmth) and one concrete fix per failing term. ffmpeg only.
- `reference.py`: palette, value and warmth of the reference images; the images stay local.
- `contact_sheet.py`: lettered grids and reference-vs-build comparisons at the render's aspect.
- `asset_swap.py`: the proxy subject becomes the real model with the same footprint and floor, the
  camera moving along its axis to keep the framing; `CREDITS.md` line per swap; generated meshes
  flagged when they fill more than 15% of the frame.
- `forge.py --scene` and `--profile`: deliver a pack from a Director build.

### Fixed

- `still.py --mask`: fog volumes were made holdouts and leaked into the subject mask; volume-only
  objects are now hidden in the mask pass.

### Added

- `showcase/`: four before/after videos made with the skill (CALVING, ASCENT, RETAKE, FLOODLINE), each
  with the final video above its Blender previz, a GIF preview, a poster and the Higgsfield credits
  of the generations used.
- README "Made with the skill" grid and Showcase table; new social card from a before/after frame.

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
