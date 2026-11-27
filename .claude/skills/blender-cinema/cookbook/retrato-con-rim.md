# Retrato con rim

## Objetivo

Separar al sujeto del fondo oscuro con un contorno de luz cálida, manteniendo la cara modelada.

## Shotlist mínimo

| id | frames | lente | movimiento | qué |
| --- | --- | --- | --- | --- |
| S010 | 96 | 85 | orbit_clean | Tres cuartos a perfil |
| S020 | 48 | 135 | static | Close-up de la mirada |

## Preset

`templates/portrait_hero/` para el brief; luz `golden_hour` como base. Busto CC0:

```bash
python3 scripts/fetch_asset.py --source polyhaven --type models --query bust --search-only
```

## Ajustes clave

- Key a 45° y 35° de elevación, grande y suave (área 1–2 m).
- Rim detrás del sujeto, azimut 150–170°, 2–3× la potencia de la key, 3800–4300 K.
- Fill del lado opuesto a −60°, una cuarta parte de la key o un rebote.
- 85–135 mm, DOF f/2–2.8 con foco en el ojo más cercano.

## Errores típicos

- Rim más fuerte que la key en cámara: el sujeto se vuelve silueta.
- Fill que contradice la dirección de la key: cara plana.
- 35 mm en un close-up: nariz grande, orejas chicas.

## Criterio de terminado

Línea de rim continua en hombro y pelo, catchlight en el ojo, fondo al menos 3 stops bajo la cara.
