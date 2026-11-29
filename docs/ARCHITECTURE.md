# Architecture

MCP decides, the CLI executes. MCP is for inspection and small changes; headless `bpy` for volume and
determinism. Every step writes a verifiable artefact to disk (`brief.json`, `scene.blend`, plates,
`still.json`, the pack) so each gate is a script's exit code, not an opinion.

## Data flow

intake → `brief.json` → `build_scene.py` (budget + layer contrast, optional `--subject-file`) →
`scene.blend` → `move.py` (baked move, judder limit) → `still.py` (plate, end plate, mask) → `guide.py`
(guide, depth and mask clips, `camera.json`) → `plate_lint.py` → `pack_shot.py --model` → upload to the
video model. `forge.py` runs the chain and stops at the first non-zero exit.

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
