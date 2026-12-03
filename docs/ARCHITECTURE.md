# Architecture

MCP decides, the CLI executes. MCP is for inspection and small changes; headless `bpy` for volume and
determinism. Every step writes a verifiable artefact to disk (`brief.json`, `scene.blend`, plates,
`still.json`, the pack) so each gate is a script's exit code, not an opinion.

## Data flow

intake → `brief.json` → `build_scene.py` (budget + layer contrast, optional `--subject-file`) →
`scene.blend` → `move.py` (baked move, judder limit) → `still.py` (plate, end plate, mask) → `guide.py`
(guide, depth and mask clips, `camera.json`) → `plate_lint.py` → `pack_shot.py --model` → upload to the
video model. `forge.py` runs the chain and stops at the first non-zero exit.

Director mode (`director.py`) wraps the same scripts in gated stages, each with an artefact and a
choice recorded in `project.json`: `reference.py` → `ref/reference.json` · `blockout.py` × 4 →
`still.py --target clay --mask` → `critic.py --composition-only` → `contact_sheet.py` · `lookdev.py` × 4
on the picked blockout → `still.py --mask` → `critic.py --reference` → sheet · `asset_swap.py` on the
picked look → plate → critic → reference-vs-build sheet · optional `animate.py` × variants on the
picked build (`motion.py` does the physics) → `guide.py` → `sound.py` on `<out>.motion.json` → sheet
· `forge.py --scene` on the last pick (`--move baked` after animate), or `render_sequence.py` →
`encode_delivery.py --audio` for `--film`. A stage only runs when every earlier stage is picked or
skipped (an optional stage that never ran is passed over); re-running a stage clears later picks.
The critic and the sheets read pixels through ffmpeg (`imgstats.py`), so they run in plain Python.

A finished film, on request: `shotlist.json` → `plan.py` → `render_sequence.py` → `encode_delivery.py` → `qc_report.py`.

## Why simple scenes

A video model animates what it can separate. Simple scenes keep three depth layers (background,
midground, subject) at least 0.25 apart in value, flat albedo and few objects, so silhouettes stay
clean and nothing high-frequency boils when the model moves the camera.

## Colour: DPX master, EXR for comp

EXR is linear and does not carry the view transform: encoding it directly loses AgX. Plates are 16-bit
PNG with AgX and no look. A film master is DPX 10-bit with AgX baked by Blender; the encoder only
converts RGB to BT.709 YUV. Multilayer EXR is for comp; encoded directly, the encoder reads the
`ViewLayer.Combined` layer and applies an approximate tonemap.

## Compatibility

Scripts set attributes behind `hasattr` and try formats in order, because pass and enum names change
between 4.2 and 5.x. See `COMPAT.md`.
