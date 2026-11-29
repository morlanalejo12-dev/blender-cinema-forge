# Clean orbit without drift

## Goal

An orbit around the subject that keeps the framing exact: the subject neither drifts from the centre
nor changes size.

## Minimal shotlist

| id | frames | lens | move | what |
| --- | --- | --- | --- | --- |
| S010 | 96 | 50 | orbit_clean | 30° orbit with ease in/out |

## Preset

```bash
python3 scripts/apply_preset.py --scene scene.blend --camera orbit_clean --target HERO --animate
```

## Key settings

- Rotate a **pivot** (empty) at the subject's centre, not the camera through position keys.
- The pivot goes at the centre of the subject's bounding box, not at the object origin.
- Update the depsgraph (`view_layer.update()`) before computing `matrix_parent_inverse`.
- Ease in/out (Bézier) on both keys; linear only for a turntable.
- Focus: `focus_distance` = camera-to-pivot distance, constant through the orbit.
- Speed: ≤ HFOV/7 per second; with easing the peak is 1.5× the average (`camera-moves.md`).

## Typical mistakes

- Camera parented with the pivot's stale matrix: the subject sits lower than planned.
- Position keys along an arc: the camera cuts inside and the subject "breathes".
- Track-to on an object that also moves: guaranteed drift.

## Definition of done

On the first and last frame the subject's centre falls on the same pixel ±1%.
