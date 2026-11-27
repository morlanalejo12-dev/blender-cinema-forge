# Órbita limpia sin drift

## Objetivo

Una órbita alrededor del sujeto que mantiene el encuadre exacto: el sujeto no se corre del centro
ni cambia de tamaño.

## Shotlist mínimo

| id | frames | lente | movimiento | qué |
| --- | --- | --- | --- | --- |
| S010 | 96 | 50 | orbit_clean | Órbita de 30° con ease in/out |

## Preset

```bash
python3 scripts/apply_preset.py --scene scene.blend --camera orbit_clean --target HERO --animate
```

## Ajustes clave

- Rotá un **pivot** (empty) en el centro del sujeto, no la cámara por keys de posición.
- El pivot va en el centro del bounding box del sujeto, no en el origen del objeto.
- Actualizá el depsgraph (`view_layer.update()`) antes de calcular el `matrix_parent_inverse`.
- Ease in/out (Bézier) en las dos keys; lineal solo para un plato giratorio.
- Foco: `focus_distance` = distancia cámara–pivot, constante durante toda la órbita.

## Errores típicos

- Cámara emparentada con la matriz vieja del pivot: el sujeto aparece más bajo de lo previsto.
- Keys de posición en arco: la cámara corta camino por dentro y el sujeto "respira".
- Track-to sobre un objeto que también se mueve: drift garantizado.

## Criterio de terminado

En el primer y el último frame el centro del sujeto cae en el mismo píxel ±1%.
