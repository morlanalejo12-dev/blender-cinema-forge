# Physical motion and sound from the motion

A car that passes the lens, a drone that lands, an object that glides through the frame: the
subject moves by physics, the camera keeps, tracks or chases it, and the sound is designed from
the same numbers. Three scripts, reusable for any SUBJECT:

| Script | Runs | Does |
|---|---|---|
| `scripts/motion.py` | plain Python | path, speed profile, attitude, camera, shake, per-frame sound data |
| `scripts/animate.py` | relaunches in Blender | keys the subject, its wheels or props and the camera; writes `<out>.motion.json` |
| `scripts/sound.py` | Python + ffmpeg | engine/props/air, Doppler, distance, pan, whoosh, ambience, −14 LUFS |

In Director mode it is the optional `animate` stage (between build and deliver):

```bash
python3 scripts/director.py animate --dir P --rig vehicle --path pass_by   # calm, normal, aggressive
python3 scripts/director.py pick    --dir P --stage animate --choice normal --why "reads as a real pass"
python3 scripts/director.py deliver --dir P            # reference pack: guide clip + depth + mask + camera
python3 scripts/director.py deliver --dir P --film     # the animation rendered, with its sound
```

Each variant gets `animate/<v>/preview.mp4` (grey guide clip with the sound), `sound.wav`,
`scene.blend` and a frame at the closest approach on `animate/sheet.jpg`. Watch the previews with
sound: the choice at this gate is timing, not light. Without Director mode:

```bash
python3 scripts/animate.py --scene build.blend --rig drone --path flyover --out anim/a.blend
python3 scripts/sound.py --motion anim/a.motion.json --out anim/a.wav [--engine loop.wav] [--ambience city.wav]
python3 scripts/forge.py --scene anim/a.blend --move baked --model reference --subject "a drone" --out packs/D1
```

## Rigs

| Rig | Body | Top speed | Accel / brake | Lateral | Parts |
|---|---|---|---|---|---|
| vehicle | 4.5 m | 14 m/s | 3 / 6 m/s² | 4 m/s² | `*wheel*` spin by distance / radius; front ones steer (atan(wheelbase · yaw rate / v)); the nose dips under braking, the body leans out of a turn; stays on the ground |
| drone | 0.35 m | 22 m/s | 14 / 16 | 18 | `*prop*` spin with throttle; tilts along thrust = acceleration + g (capped at 55°) |
| object | 1 m | 3 m/s | 2 / 2 | 3 | glides; banks into turns, noses up when it climbs |

Limits scale with the subject's size (same body lengths per second at any scale), so a 1 m model car
looks like the real one; the speed labels and the sound are converted back to real scale.
Variants scale speed and accelerations: calm 0.6, normal 1.0, aggressive 1.5 (and the shake).
The speed in a curve never exceeds √(a_lat / curvature); each segment is crossed at constant
acceleration, so a stop really stops.

Name the parts: `SUBJECT*` for the subject, `*wheel*` / `*prop*` in the part names. An imported
model keeps parts with those words apart (build_scene, asset_swap); everything else is joined.
`--forward` is the axis the model's front faces (`--forward=-y` for glTF and most Blender models;
write it with `=`, a value that starts with `-` is otherwise read as an option).

## Paths

Laid out from the camera and the subject's mark (where it was framed), so the motion crosses the
composition that was chosen. `--waypoints "x,y,z;x,y,z;..."` for your own (Catmull-Rom through them).

| Path | Motion | Pair (start/end plates) works? |
|---|---|---|
| pass_by | crosses the frame through the mark | no: the subject is out of frame on both ends; use `--model reference` |
| approach | from far to a stop on the mark (+0.5 s hold) | yes |
| depart | from rest on the mark, away | yes |
| s_curve | snakes toward the camera through the mark | yes |
| flyover | over the camera and through the mark (drones) | reference |

`forge.py --move baked` warns when the subject is out of the start plate.

## Camera

- `keep`: the composed camera stays; only the shake moves it.
- `track`: stays in place and pans/tilts to follow, on a critically damped spring (no overshoot).
- `chase`: follows behind at the composed offset, on the same spring.
- `--shake none | tripod | handheld | shoulder | vehicle`: a few seeded sines in the style's
  frequency band (pink-ish), deterministic per `--seed`. Chase + handheld becomes `vehicle`.
- Depth of field focuses on the subject's rig, so focus rides with it.

## Sound

| From the motion | Becomes |
|---|---|
| throttle and speed | engine pitch (vehicle: 32 + 70·throttle + 3.2·v Hz), prop buzz (drone), air (object) or the playback rate of your loop |
| radial speed | Doppler c / (c + v): pitch drops as it passes |
| distance | level ref/d and air absorption (one-pole low-pass, ~16 kHz near, a few kHz at 100 m) |
| pan | equal-power stereo |
| closest approach | a whoosh when it passes fast and close |

The synthesized engine is for timing; for the final mix bring CC0 recordings (`--engine`,
`--ambience`; BigSoundBank, freesound CC0; see `references/sound-design.md`). Mastered with two
passes of ffmpeg loudnorm to −14 LUFS integrated, true peak ≤ −1 dBTP.

## Delivery

- `--move baked` (forge, or `director.py deliver` after an animate pick): no move is added, the
  start and end plates are the first and last keyed frames, the prompt says the motion is already
  in the keyframes and keeps the timing. Default model after animate: `reference` (the guide clip
  carries the motion; take the look from the start plate).
- `--film`: `render_sequence.py` + `encode_delivery.py` with the variant's sound. Draft: 50% and
  16 samples, one mp4; `--quality final`: 100% and 128 samples, ProRes master + mp4 + webm.

## Failures

| Symptom | Cause | Fix |
|---|---|---|
| wheels slide or spin backwards | wrong `--forward` | the axis the model's nose points to |
| wheels do not turn | parts joined on import, or not named `*wheel*` | rename the parts and import again |
| "subject is out of frame on the start plate" | pass_by or flyover with a pair | `--model reference`, or approach/depart/s_curve |
| the car is too slow for the shot | rig limits | `--variants aggressive` or `--speed` in m/s (animate.py) |
| sound too thin | synthesized stand-in | `--engine` with a recording of the real source |
