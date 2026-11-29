# Portrait with rim light

## Goal

Separate the subject from a dark background with a warm outline of light, keeping the face modelled.

## Minimal shotlist

| id | frames | lens | move | what |
| --- | --- | --- | --- | --- |
| S010 | 96 | 85 | orbit_clean | Three-quarter to profile |
| S020 | 48 | 135 | static | Close-up of the gaze |

## Preset

`templates/portrait_hero/` for the brief, or the simple `portrait_stage` archetype; light `golden_hour`
as a base. A CC0 bust:

```bash
python3 scripts/fetch_asset.py --source polyhaven --type models --query bust --search-only
```

## Key settings

- Key at 45° and 35° elevation, big and soft (a 1–2 m area light).
- Rim behind the subject, azimuth 150–170°, 2–3× the key's power, 3800–4300 K.
- Fill on the opposite side at −60°, a quarter of the key or a bounce.
- 85–135 mm, f/2–2.8 focused on the nearest eye.

## Typical mistakes

- A rim stronger than the key on camera: the subject becomes a silhouette.
- A fill that contradicts the key's direction: a flat face.
- 35 mm on a close-up: big nose, small ears.

## Definition of done

Continuous rim line on shoulder and hair, a catchlight in the eye, background at least 3 stops under the face.
