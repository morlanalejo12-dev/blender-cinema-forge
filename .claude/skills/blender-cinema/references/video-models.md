# Video models: carry modes and packs

One scene, four ways to hand it to a video model. Pick by what the model accepts, never by habit.
`scripts/forge.py` runs the whole chain; each step is also a script you can run alone.

## Carry: who moves the camera

Exactly one of these moves the camera. Two at once (a baked move plus a preset, or a guide clip plus a
camera sentence in the prompt) fight each other and the result drifts.

| Carry | What you upload | Who moves the camera | Default for |
| --- | --- | --- | --- |
| `preset` | one start plate | the model's preset, or the prompt | `higgsfield` |
| `pair` | start and end plates of a baked move | the two keyframes; the preset holds (`Static`) | `kling`, `generic` |
| `guide` | start plate + grey reference clip | the clip | `reference` |

Moves `move.py` cannot bake (`fpv`, `bullet_time`, `pov`, `parallax_slide`) always fall
back to `preset`; a `reference` pack refuses them, because there is no clip without a baked move.

## Models

- **`higgsfield`**: `preset.txt` holds a name verified on higgsfield.ai/camera-controls
  (`presets/higgsfield_map.json`, with source and date). A pair gets the hold preset.
- **`kling`**: `kling.json` holds only fields read in public docs (`presets/models.json`): `image_tail`
  for an end frame (pro mode) or `camera_control` type `simple` with one non-zero axis in `-10..10`.
  Only `truck_*` (horizontal) and `crane_*` (vertical) are mapped: the public docs disagree on the
  axes and signs of pan, tilt and zoom, so those moves stay in the prompt. Strength 5 is a starting
  point, not a measured value.
- **`generic`**: any image-to-video model. With a pair, upload both frames if the model takes an end
  frame; otherwise the prompt names the move.
- **`reference`**: models that take a video next to the image (reference-to-video, 3D-to-video). Upload
  the start plate as the image and `guide.mp4` as the reference video. The prompt never describes the
  camera; it says to follow the clip and to take look from the image.

A carry a model does not take (`--model kling --carry guide`) fails before anything is rendered.
`higgsfield`, `kling` and `generic` take `preset` or `pair`; `reference` takes `guide`.

`turntable` alone is ambiguous, so `forge.py` and `pack_shot.py` ask for `camera_turntable` or
`subject_turntable`. `move.py` still bakes the old camera path for it, with a warning, and old packs read
as `camera_turntable`.

## Precedence, time and reruns

- Shot, then project, then command line, then default. `--override NAME` puts the command line first.
- `fps` is exact (`24000/1001`); `duration_frames` is the length. Limits: 1-30 s per shot, 10 s per
  edited shot, 600 s per sequence.
- A pack is built in a temporary folder and published when complete, so a failure keeps the previous
  pack. Files you edited are kept as `*.operator.*`. Two runs on one folder: the second is refused.

## Approved shot and final video

`shot.json` (`bcf.shot/1`) is the approved shot: timing, files with hashes, framing track. A batch adds
`sequence.json` with the cut frames. `manifest.py PACK --verify` checks the files.
`guide_check.py PACK` checks the guide, depth and mask clips against the camera data.

`compare.py --plan PACK --video final.mp4 --out report` measures rate, length, aspect, cuts and the
subject's place in the frame. Exit 0 match, 3 deviates, 4 indeterminate. If the final looks unlike the grey
guide, the subject cannot be found by itself: pass `--annotations` with a person's marks. Screen
displacement does not prove which 3D path the camera took.

### Blender motion, AI look (the "animate in Blender, make it real" route)

The baked move is the motion; the video model only adds the look. Two steps:

1. A photoreal version of the start plate from any image model, keeping its framing exactly.
2. Seedance 2.5 reference-to-video on Higgsfield, with the request in the pack's `seedance.json`:
   `video_urls` holds the guide clip (motion reference) and `image_urls` the photoreal frame (look
   reference). Documented fields: `video_urls` (up to 10), `image_urls` (up to 30), `duration` 4–30 s,
   `aspect_ratio` 16:9, 4:3, 1:1, 3:4, 9:16 or 21:9, `resolution` 480p, 720p or 1080p,
   `generate_audio`. Media must be public URLs.

Alternative on the same service: Genjutsu Restyle keeps a source video's motion and composition and
restyles it (`video_url` of 4 s or more and up to 200 MiB, up to 5 `image_urls`). It needs a
`preset_id` from its style catalog, so check the catalog instead of assuming a photoreal style exists.

Both need a clip of 4 s or more: forge with `--seconds 4` or longer. With the MCP connector the agent
uploads the files itself; ask for the cost before every generation. Sources, read 2026-11-30:
docs.higgsfield.ai "Seedance 2.5 — Reference to video" and "Genjutsu — Restyle".

## Baked moves (`move.py`)

Every frame is keyed. Ease in and out (smoothstep, peak speed 1.5× the average); the two turntables are linear.

| Move | Default | Keeps |
| --- | --- | --- |
| `dolly_in` / `dolly_out` | 25% of the camera-subject distance | rotation |
| `truck_left` / `truck_right` | 20% of the distance, sideways | rotation |
| `crane_up` / `crane_down` | 30% of the distance, vertical | aim at the subject |
| `orbit` | 90% of the judder limit | distance, aim |
| `camera_turntable` | camera goes round 360°, linear | subject still, distance, aim |
| `subject_turntable` | subject turns 360° on its vertical axis, linear | camera locked, background still |
| `pan_left` / `pan_right` | 90% of the judder limit | position |
| `crash_zoom_in` | focal length × 1.6 | position, rotation |
| `rack_focus` | focus from 3× the subject distance to the subject, f/2 or wider | position, rotation, lens |

Judder limit: eased peak ≤ HFOV/7 °/s (HFOV of the image width, so a 9:16 frame gets a lower limit) (`framing.max_pan_deg_s`; 5.66 °/s at 50 mm), so a 5 s orbit at
50 mm is at most 18.9°. A larger `--arc` fails unless `--allow-fast`. `--amount` and `--arc` override
the defaults. The move is stored in the scene (`bcf_move`), copied into `still.json` and read by
`pack_shot.py`.

## Guide clips (`guide.py`)

- `guide.mp4`: Workbench playblast, material colours, studio light. Layout and timing, not look.
- `depth.mp4`: near white, far black, normalised to the subject's depth range plus room behind it.
- `mask.mp4`: the subject (`SUBJECT*`) white on black, every frame.
- `camera.json`: per frame `c2w_blender` (camera looks −Z, +Y up), `w2c_opencv` (+Z forward, +Y down),
  `fx fy cx cy` in pixels (square pixels, no lens shift) and the lens in mm.

Reference-video inputs commonly accept 2–15 s; `guide.py` warns outside that range. Check your model's
own limit before uploading.

## Your own model

`build_scene.py --subject-file model.glb` (also `.gltf .obj .fbx .stl .ply .usd .usda .usdc .usdz`)
replaces the placeholder subject: meshes are joined into one `SUBJECT`, scaled uniformly so the largest
dimension matches the placeholder, and set on the same floor. The camera is re-solved for archetypes
that use the framing solver (`product_void`, `portrait_stage`, `abstract_loop`). Its materials and
textures are yours and sit outside the scene budget; the rest of the scene keeps the budget.
