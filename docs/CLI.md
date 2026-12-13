# Command line

All scripts live in `.claude/skills/blender-cinema/scripts/`; below, `S` is that folder. "Python"
scripts run with `python3` (on Windows `py` or `python`) and find Blender themselves. "Blender"
scripts run inside it: `blender -b scene.blend -P $S/<script>.py -- <flags>`. Every script prints
one line with a hint on failure; `BCF_DEBUG=1` shows the traceback.

## The usual path

```bash
python3 $S/doctor.py
python3 $S/forge.py --subject "a ceramic vase" --move dolly_in --model kling --out packs/S010
python3 $S/submit.py packs/S010
```

## forge.py (Python)

Runs intake, build_scene, move, still, guide and pack_shot, and stops at the first failure.

- `--subject TEXT`: what is in the shot, plainly. Required unless you pass `--shots`.
- `--purpose`: `packshot` (default), `hero`, `establishing`, `interior`, `character` or `abstract`. It picks
  the set: product_void, portrait_stage (hero and character), landscape_layer, interior_corridor, abstract_loop.
- `--move NAME`: a move or alias from `presets/higgsfield_map.json`. Default `static`.
- `--model`: `higgsfield` (default), `kling`, `generic` or `reference`.
- `--carry`: `preset`, `pair` or `guide`, to override how the model's default carries the camera.
- `--out DIR`: the pack folder. Brief and scene are written there too.
- `--subject-file PATH`: your model, `.glb .gltf .obj .fbx .stl .ply .usd*`.
- `--scene PATH`: your own `.blend`. No set is built; it needs an active camera.
- `--subject-prefix NAME`: name prefix of the subject objects in `--scene`. Default `SUBJECT`.
- `--aspect`: 16:9 (default), 9:16, 1:1, 4:5, 2.39:1 or 21:9.
- `--seconds N`: length of the move, default 5. Seedance needs 4 or more.
- `--keep TEXT`: what the prompt asks the model to keep identical.
- `--quality`: `draft` (1280 px, 32 samples, default) or `final` (2048 px, 128 samples).
- `--target`: `plate` (default) or `clay`, grey shapes without materials.
- `--engine`: `cycles` (default) or `eevee`, seconds per plate on any GPU.
- `--force`: write the pack even if plate_lint fails.
- `--shots FILE`: a shot list (`assets/shotlist.schema.json`); one pack per shot in `--out/<id>`.

It warns when the preset map is more than 60 days old.

## submit.py and collect.py (Python)

`submit.py PACK` lints the plates and writes `PACK/submit.md` with the request for the pack's
model. `--profile plate|clay|packshot` picks the lint profile, `--force` writes it anyway.

For reference packs only: `--print-curl` prints the Seedance 2.5 call, and `--api` sends it with
`HF_API_KEY_ID` and `HF_API_KEY_SECRET` from the environment. Both need `--video-url` and
`--image-url`, public URLs of `guide.mp4` and the photoreal first frame. The request id goes to
`PACK/job.json`.

`collect.py FOLDER` works on a results folder (`pack/`, `notes.md`, clips). `--job pack/job.json
--as with-pack` polls and downloads the video (`--wait` keeps polling up to 30 minutes);
it needs the same two variables, sent only to `api.higgsfield.ai`, and stops at 1 GiB.
`--file clip.mp4 --as control` copies one you downloaded. It writes a contact sheet per clip
and prints the table row. `--readme PATH` replaces that row in the README.

## The steps one by one

`intake.py` (Python) writes `brief.json`. Without flags it asks six questions. `--from-flags`
never asks and takes defaults; `--subject`, `--purpose`, `--move`, `--aspect`, `--duration-s`,
`--keep` and `--brand` answer them. `--out` defaults to `brief.json`.

`build_scene.py` (Python) builds a set and saves it. `--archetype` is one of product_void,
portrait_stage, interior_corridor, landscape_layer or abstract_loop. Also `--out`, `--brief`,
`--detail simple|rich`, `--res`, `--samples`, `--frames` and `--subject-file`.

`move.py` (Python) bakes a camera move into a new `.blend` (`--out`, never over the source).
`--scene`, `--move`, `--seconds` or `--frames`, `--subject`; `--amount` is the fraction of distance, the zoom
factor or the rack start; `--arc` is degrees for orbit and pan; `--allow-fast` skips the
HFOV/7 judder limit. 14 moves bake: static, dolly_in, dolly_out, truck_left, truck_right,
crane_up, crane_down, pan_left, pan_right, orbit, camera_turntable, subject_turntable, crash_zoom_in, rack_focus.

`still.py` (Blender) renders plates. `--out`, `--shot`, `--target plate|clay|control`,
`--aspect`, `--long-edge` (2048), `--frame`, `--pair` for start and end, `--samples`,
`--engine`, `--mask`, `--subject`.

`guide.py` (Blender) renders the grey guide clip and `camera.json`. `--out`, `--aspect`,
`--long-edge` (1280), `--depth`, `--mask`, `--subject`, `--keep-frames`.

`pack_shot.py` (Python) writes the pack. `--dir`, `--subject`, `--move` (default: the baked
one), `--keep`, `--speed slow|medium|fast`, `--model`, `--profile`, `--force`.

`plate_lint.py` (Python) checks plates: `plate_lint.py PNG... [--profile] [--move] [--json]`.
Exit 1 on a failure.

## Blockouts

`camcheck.py` (Blender) checks the camera frame by frame. `--subject` takes comma-separated
prefixes, `--ignore` prefixes the camera may pass through, `--clearance` (0.4 m), `--max-turn`
and `--max-roll` (3 degrees per frame), `--allow-turn 96-110,300-305` for intended flicks,
`--json`.

`previz.py` (Blender) renders the blockout. `--out` (.mp4), `--start`, `--end`, `--percent`
(100), `--samples` (8), `--plan` for a colour-ID cast, `--neutral-env`. Set `BCF_NO_GPU=1` on a
machine without OpenGL.

`kit.py` (Python) turns `project.json` into GUION.md, PROMPTS.md and COWORK.md. `--out`, `--zip`.

## Maintenance

`doctor.py` (Python) checks the tools. `--strict` exits 1 on a missing one, `--install` offers
each install command (`--yes` skips the question), `--no-gpu` skips the GPU probe, `--json`.

`verify_presets.py` (Python) compares the preset map with higgsfield.ai/camera-controls and exits
1 when a name is gone. `--offline` checks the JSON structure only, `--html FILE` uses a saved page.
