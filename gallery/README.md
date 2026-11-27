# Galería

Renders reales de los templates, sin retoque. Cycles en CPU (Intel i7-12650H, sin GPU compatible),
Blender 5.2.2 LTS, AgX, OIDN. Los tiempos incluyen renders que compartieron la CPU entre sí.

| Plano | Template | Preset | Resolución | Muestras | Minutos |
| --- | --- | --- | --- | --- | --- |
| [Producto](product.jpg) | `product_turntable` | `product_orbit` + `clean_commercial` | 1920×1080 | 128 | 4.4 |
| [Corredor sci-fi](corridor.jpg) | `sci_fi_corridor` | escena por defecto | 1920×1080 | 128 | 29.7 |
| [Establishing al atardecer](landscape.jpg) | `landscape_establishing` | escena por defecto, `--fog 0` | 1920×1080 | 128 | 3.7 |
| [Turntable, frame 48](turntable_f048.jpg) del clip de 96 frames | `product_turntable` | `product_orbit` + `clean_commercial` | 1280×720 | 64 | 108.6 total (≈68 s/frame) |

El clip completo es el GIF del README (`docs/media/demo.gif`), encodeado con `encode_delivery.py` y
con `qc_report.py` en verde (0 bloqueantes). El corredor es el más caro: volumen de haze y muchas
superficies emisivas.

## Reproducir

```bash
S=.claude/skills/blender-cinema
blender -b --factory-startup -P $S/templates/product_turntable/scene.py -- --out p.blend --res 1280x720 --samples 64
python3 $S/scripts/apply_preset.py --scene p.blend --camera product_orbit --look clean_commercial --target BOTTLE --animate
blender -b p.blend -P $S/scripts/render_sequence.py -- --out renders/S010 --shot S010
python3 $S/scripts/encode_delivery.py --frames renders/S010 --out dist --name demo
```
