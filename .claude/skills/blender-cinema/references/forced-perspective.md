# Forced perspective and framing

All of it lives in `scripts/framing.py` (pure Python, tested in `tests/test_framing.py`). Distances in
metres, lenses and sensors in mm.

## Perspective exaggeration

Something `δ` metres closer than a reference at distance `D` looks scaled by:

```text
E = D / (D − δ)
```

At 10 m, something 1 m closer looks 1.111× (11% bigger). At 2 m, the same metre gives 2×. That is why a
wide lens up close exaggerates and a long lens far away flattens: the focal length does not change `E`,
the distance does.

## Dolly zoom

To keep the subject the same size while the camera goes from `D₁` to `D₂`:

```text
f₂ = f₁ · D₂ / D₁
```

50 mm at 4 m becomes 25 mm at 2 m. Animate focal length and distance on the same curve, or the subject breathes.

## FOV ↔ mm

```text
FOV = 2 · atan(sensor / (2 · f))        f = sensor / (2 · tan(FOV / 2))
```

With a 36 mm wide sensor, 50 mm = 39.60° horizontal. The sensor that matters is the one on the axis you measure.

## The vertical sensor error

With `sensor_fit` AUTO or HORIZONTAL and a landscape frame, Blender fits `sensor_width` to the image
width. The real vertical sensor is:

```text
sensor_vertical = sensor_width × res_y / res_x      # 36 × 1080 / 1920 = 20.25 mm
```

It is **not** `sensor_height` (24 mm by default): that value is only used with VERTICAL fit. Compute
the distance with 24 mm and the subject comes out 24 / 20.25 = **18.5% bigger** than asked, and nothing
fails or warns.

Verified in Blender 5.2.2: `camera.view_frame()` with 50 mm, AUTO and 1920×1080 gives 20.2500 mm vertical.

## Distance for a framing

```text
distance = (subject_height / fill) × f / sensor_vertical
```

0.25 m at 72% of the height, 85 mm, 1920×1080: 1.4575 m.

`apply_preset.py --subject OBJ --fill 0.6` and `build_scene.py` use this formula with the object's
bounding box height and place the camera at that **3D** distance from the target.

**Measured limit.** The formula is exact for a flat subject facing the camera. A subject with depth
projects bigger, because its front face is closer: in the `product_turntable` template (bottle 0.88 m
tall and 0.34 m deep, camera 0.55 m above the centre), asked 72%, measured 75.9%. For deep objects, ask
for a 5% smaller `fill` or measure with `world_to_camera_view` and correct.
