# Establishing shot at sunset

## Goal

A wide shot that places the viewer: where we are, what time it is, what matters. Low sun, air with
depth, one clear subject.

## Minimal shotlist

| id | frames | lens | move | what |
| --- | --- | --- | --- | --- |
| S010 | 120 | 24–35 | crane_down | From the sky to the subject |
| S020 | 72 | 135 | static | Subject compressed against the sun |

## Preset

`templates/landscape_establishing/` (lighthouse, cliff, sea, physical sky, optional low fog), or the
simple `landscape_layer` archetype for a plate.

```bash
blender -b --factory-startup -P templates/landscape_establishing/scene.py -- --out scene.blend --sun-bearing 112
```

## Key settings

- `MULTIPLE_SCATTERING` sky (5.x) with the sun at 3–5° elevation; the sun lamp on the same azimuth.
- Camera on the terrain looking **along** the coast: a grazing cliff does not read as a wall.
- Fog in a box whose density falls with height; the box much bigger than the frame.
- Sun in frame only with a level horizon.

## Typical mistakes

- Sun behind the camera: a grey, flat sky.
- A dense fog box: it reads as an orange floor.
- Fog with the sun under 5°: long shadows cut it into curved bands over the sea. Turn it off (`--fog 0`) or raise the sun.
- Camera at the foot of the cliff: the shot is a wall.

## Definition of done

The place reads in one second, level horizon, subject on a third, sun reflection in the water, no
volume edge visible.
