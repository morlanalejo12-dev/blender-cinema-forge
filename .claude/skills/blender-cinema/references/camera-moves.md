# Camera moves

## Hard rules

- Never overshoot the camera: camera overshoot reads as operator error.
- Position, aim and focus are three different objects (pivot or rig, target, focus object).
- A hold is part of the move: 1–2 s of stillness on the hero frame.
- Offset camera, product, focus and lights by 3 to 8 frames: nothing starts on the same frame.
- Set the sensor before naming a focal length. This file assumes 36 mm, AUTO fit, 16:9.

## Where the numbers come from

**Maximum rotation speed.** RED Digital Cinema recommends panning no faster than one image width every
7 seconds at 24 fps and a 180° shutter, so judder stays acceptable
([source](https://www.reddigitalcinema.com/red-101/camera-panning-speed)). In an orbit or a pan the
background sweeps at the camera's angular speed, so the limit is `horizontal FOV / 7` degrees per
second. `scripts/framing.py --lens 50` computes it:

| Lens | Horizontal FOV | Maximum (°/s) |
| --- | --- | --- |
| 18 mm | 90.00° | 12.86 |
| 24 mm | 73.74° | 10.53 |
| 35 mm | 54.43° | 7.78 |
| 50 mm | 39.60° | 5.66 |
| 85 mm | 23.91° | 3.42 |
| 135 mm | 15.19° | 2.17 |

**Easing raises the peak.** With two Bézier keys (Blender's default ease in/out) the peak is 1.5× the
average: measured on the F-curve of the `product_turntable` template, an 11.37°/s peak against a
7.58°/s average. To respect the limit, the **average** has to stay at 2/3 of the maximum.

**A real case in this repo.** The demo (`product_orbit`, 30° in 96 frames at 50 mm) averages 7.5°/s and
peaks at 11.4°/s: twice RED's limit. The 180° motion blur hides it on a product over black, but a
textured background would show the judder. To comply: ≥ 128 frames with a linear move, or ≥ 191
frames with easing. With image-to-video the model makes the move, so this matters for baked moves.

**Durations.** They come from the rules in `SKILL.md`: 2–8 s shots and a 1–2 s hold inside that.
Where there is no documented figure, the table says so.

## The eleven moves

Speeds at 50 mm unless stated; for other lenses use the table above.

| Move | Duration | Speed (average) | Easing | Rig | Failure mode |
| --- | --- | --- | --- | --- | --- |
| Orbit | 4–8 s + hold | ≤ 3.8°/s with easing (2/3 of 5.66) | Bézier in/out | Camera parented to a pivot at the bbox centre | Pivot at the object origin: the subject drifts |
| Reveal arc | 3–6 s + hold | ≤ 3.8°/s with easing | Long ease-out, ends still | Pivot + a target that enters frame at the end | The revealed object enters before the arc ends |
| Turntable (`subject_turntable`) | 4–8 s, no hold if looping | No practical limit for small objects (note 1) | Linear | The object spins on an empty; the camera is still | Easing on a loop: a jump at the cut |
| Dolly in | 3–6 s + hold | No documented figure in m/s; judge it in the animatic | Short ease-in, long ease-out | Camera on a rail (empty) that translates | Long lens: the dolly does not read, it looks like a zoom |
| Push in | 2–5 s | No documented figure; slower than the dolly | Gentle ease in/out | Like the dolly, shorter travel | Ending closer than the shot's minimum focus distance |
| Arc with push | 4–8 s + hold | Rotation part ≤ 3.8°/s with easing | Bézier in/out, rotation and push offset 3–8 frames | Rotating pivot + camera moving along its axis | Rotation and push start together: it looks mechanical |
| Crane | 4–8 s + hold | If the camera tilts, the tilt counts as rotation: ≤ 3.8°/s | Ease in/out | Pedestal (empty) that rises or falls, camera with track-to | Horizon tilting because the target is not level |
| Parallax slide | 3–6 s | Background ≤ 5.66°/s apparent; the foreground may move faster | Linear or very gentle ease | Lateral translation, camera not rotating | Foreground crossing the frame in under 7 s and juddering |
| Rack focus | 1–2 s of change | Not applicable (no motion) | Ease in/out on `focus_distance` | Separate focus object (empty) moving between A and B | Focus animated as a number: lost when the camera moves |
| Whip pan | No documented figure: as long as the blur reads | Breaks the rule on purpose: the blur is the point | Abrupt ease-in and ease-out | Camera rotation, 180° motion blur mandatory | No motion blur: the jump between frames shows |
| Hero hold | 1–2 s | 0 | Nothing moves; only light micro-variation if needed | Still camera, constant keys | A 0.5 s hold reads as a mistake, not a pause |

Note 1, turntable: what crosses the frame is the object's surface, not the background. A point at radius
`r` moves at `ω·r`; to take 7 s to cross a frame of width `W`, `ω ≤ W / (7·r)`. In the template
(`r` ≈ 0.3 m, `W` = 3.74 m at 5.2 m and 50 mm) that gives 102°/s: the 90° turn in 4 s (22.5°/s) is far below.

## Quick check

```bash
python3 scripts/framing.py --lens 50          # FOV and maximum speed
```

Then measure the real peak on the F-curve, not the average: with easing it is 1.5× higher.
