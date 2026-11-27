# Producto sobre negro

## Objetivo

Packshot de lujo: el producto flota en negro, los bordes se dibujan con luz y el material se lee
sin reflejos sucios.

## Shotlist mínimo

| id | frames | lente | movimiento | qué |
| --- | --- | --- | --- | --- |
| S010 | 96 | 50 | orbit_clean | Órbita de 30° con el plato girando |
| S020 | 72 | 100 | push_in | Macro del logo |

## Preset

`templates/product_turntable/` + cámara `product_orbit` + look `clean_commercial`.

```bash
blender -b --factory-startup -P templates/product_turntable/scene.py -- --out scene.blend
python3 scripts/apply_preset.py --scene scene.blend --camera product_orbit --look clean_commercial --target BOTTLE --animate
```

## Ajustes clave

- Mundo casi negro (0.004), nunca 0 puro: el piso necesita algo que reflejar.
- Tiras de luz finas a los costados para el canto del vidrio; con **light linking** solo iluminan el producto.
- Luz trasera con `visible_camera = False` y radiancia baja (~0.5): el líquido brilla sin que se vea el panel.
- Cáusticas apagadas, `transmission_bounces` 8, OIDN.

## Errores típicos

- Charcos de luz en el piso: luces sin light linking o con `spread` mal usado.
- Panel trasero blanco a través del vidrio: radiancia > 1; bajá la potencia, no el tamaño.
- Logo ilegible: DOF demasiado abierto; f/4 para un frasco entero.

## Criterio de terminado

Bordes del vidrio continuos, logo legible a 720p, nada clipeado salvo el brillo especular del metal,
negro de fondo sin banding en el H.264.
