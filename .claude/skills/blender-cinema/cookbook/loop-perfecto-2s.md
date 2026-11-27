# Loop perfecto de 2 s

## Objetivo

48 frames que se repiten sin salto visible: para redes, fondos web y GIFs.

## Shotlist mínimo

| id | frames | lente | movimiento | qué |
| --- | --- | --- | --- | --- |
| S010 | 48 | 50 | turntable | Plato que gira 90° (simetría de 4) o 360° |

## Preset

`templates/product_turntable/` con `--frames 48`.

## Ajustes clave

- El frame 49 tiene que ser igual al frame 1: rendereá 1–48 y animá hasta 49.
- Interpolación **lineal** en todo lo que gira; ease rompe el loop.
- Rotación que respete la simetría del objeto: 90° para un frasco rectangular, 360° si no es simétrico.
- Ruido, partículas y texturas animadas con período que divida 48 frames.
- Seed fija por frame (`cycles.use_animated_seed = False`) para que el grano no salte en el corte.

```bash
blender -b scene.blend -P scripts/render_sequence.py -- --out renders/loop --shot S010 --start 1 --end 48
python3 scripts/encode_delivery.py --frames renders/loop --out dist --name loop --animatic
ffmpeg -stream_loop 3 -i dist/loop.mp4 -c copy dist/loop_x4.mp4
```

## Errores típicos

- Animar 1–48 y rendear 1–48: el último y el primero son iguales y el loop "tartamudea".
- Motion blur que mira frames fuera del rango: el primer frame no matchea.

## Criterio de terminado

`loop_x4.mp4` visto a 100% no muestra ningún salto en los cortes.
