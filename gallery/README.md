# Gallery

Real renders from the templates, untouched. Cycles on CPU (Intel i7-12650H, no supported GPU),
Blender 5.2.2 LTS, AgX, OIDN. Some timings include renders that shared the CPU.

| Shot | Template | Preset | Resolution | Samples | Minutes |
| --- | --- | --- | --- | --- | --- |
| [Clay plate, frame 40](plate_clay.jpg) | `product_turntable` | `still.py --target clay`, lint `clay` OK | 1920×1080 | 128 | 2.7 |
| [Neutral plate, frame 40](plate_neutral.jpg) | `product_turntable` | `still.py --target plate`, lint `packshot` OK | 1920×1080 | 128 | 3.2 |
| [Graded result, frame 40](product.jpg) | `product_turntable` | `product_orbit` + `clean_commercial` | 1920×1080 | 128 | 3.0 |
| [Sci-fi corridor](corridor.jpg) | `sci_fi_corridor` | default scene | 1920×1080 | 128 | 29.7 |
| [Establishing shot at sunset](landscape.jpg) | `landscape_establishing` | default scene, `--fog 0` | 1920×1080 | 128 | 3.7 |
| [Turntable, frame 48](turntable_f048.jpg) of the 96-frame clip | `product_turntable` | `product_orbit` + `clean_commercial` | 1280×720 | 64 | 91.9 total (≈57 s/frame) |

The first three rows are the stages of the same frame: clay plate (shape and motion), neutral plate
(what goes to the image-to-video model) and graded result (final look, only when a film is asked for).
The product was re-rendered in v1.2.1 with the floor, plinth and back light raised.

The full clip is the README GIF (`docs/media/demo.gif`), encoded with `encode_delivery.py` and
`qc_report.py` green (0 blockers). The corridor is the most expensive: haze volume and many emissive
surfaces.

## Reproduce

```bash
S=.claude/skills/blender-cinema
blender -b --factory-startup -P $S/templates/product_turntable/scene.py -- --out p.blend --res 1280x720 --samples 64
python3 $S/scripts/apply_preset.py --scene p.blend --camera product_orbit --look clean_commercial --target BOTTLE --animate
blender -b p.blend -P $S/scripts/render_sequence.py -- --out renders/S010 --shot S010
python3 $S/scripts/encode_delivery.py --frames renders/S010 --out dist --name demo
```
