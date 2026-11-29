# Perfect 2-second loop

## Goal

48 frames that repeat without a visible jump: for social, web backgrounds and GIFs. The simple
`abstract_loop` archetype is built this way.

## Minimal shotlist

| id | frames | lens | move | what |
| --- | --- | --- | --- | --- |
| S010 | 48 | 50 | turntable | A plinth turning 90° (4-fold symmetry) or 360° |

## Preset

`templates/product_turntable/` with `--frames 48`, or `build_scene.py --archetype abstract_loop`.

## Key settings

- Frame 49 has to equal frame 1: render 1–48 and animate up to 49.
- **Linear** interpolation on everything that turns; easing breaks the loop.
- A rotation that respects the object's symmetry: 90° for a rectangular bottle, 360° if it is not symmetric.
- Noise, particles and animated textures with a period that divides 48 frames.
- A fixed seed per frame (`cycles.use_animated_seed = False`) so the grain does not jump at the cut.

```bash
blender -b scene.blend -P scripts/render_sequence.py -- --out renders/loop --shot S010 --start 1 --end 48
python3 scripts/encode_delivery.py --frames renders/loop --out dist --name loop --animatic
ffmpeg -stream_loop 3 -i dist/loop.mp4 -c copy dist/loop_x4.mp4
```

## Typical mistakes

- Animating 1–48 and rendering 1–48: the last and first frames match and the loop stutters.
- Motion blur sampling frames outside the range: the first frame does not match.

## Definition of done

`loop_x4.mp4` viewed at 100% shows no jump at the cuts.
