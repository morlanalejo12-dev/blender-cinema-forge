# Establishing al atardecer

## Objetivo

Plano general que sitúa al espectador: dónde estamos, a qué hora, qué importa. Sol bajo, aire con
profundidad, un sujeto claro.

## Shotlist mínimo

| id | frames | lente | movimiento | qué |
| --- | --- | --- | --- | --- |
| S010 | 120 | 24–35 | crane_down | Del cielo al sujeto |
| S020 | 72 | 135 | static | Compresión del sujeto contra el sol |

## Preset

`templates/landscape_establishing/` (faro, acantilado, mar, cielo físico, niebla baja).

```bash
blender -b --factory-startup -P templates/landscape_establishing/scene.py -- --out scene.blend --sun-bearing 112
```

## Ajustes clave

- Cielo `MULTIPLE_SCATTERING` (5.x) con el sol a 3–5° de elevación; el sun lamp con el mismo azimut.
- Cámara sobre el terreno mirando **a lo largo** de la costa: el acantilado rasante no parece una pared.
- Niebla en una caja con densidad que cae con la altura; caja mucho más grande que el encuadre.
- Sol dentro de cuadro solo si el horizonte está nivelado.

## Errores típicos

- Sol detrás de la cámara: cielo gris y plano.
- Caja de niebla densa: se lee como suelo naranja.
- Niebla con el sol bajo 5°: las sombras largas la cortan en bandas curvas sobre el mar. Apagala (`--fog 0`) o subí el sol.
- Cámara a la altura del pie del acantilado: el plano es una pared.

## Criterio de terminado

Se lee el lugar en un segundo, horizonte nivelado, sujeto en tercios, reflejo del sol en el agua,
ningún borde de volumen visible.
