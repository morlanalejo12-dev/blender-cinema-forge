# Movimientos de cámara

## Reglas duras

- Nunca sobrepasés la cámara: el overshoot de cámara se lee como error de operador.
- Posición, apuntado y foco son tres objetos distintos (pivot o rig, target, objeto de foco).
- Un hold es parte del movimiento: 1–2 s de quietud en el frame héroe.
- Desfasá cámara, producto, foco y luces entre 3 y 8 frames: nada arranca en el mismo frame.
- Fijá el sensor antes de nombrar una focal. Todo este archivo asume 36 mm, ajuste AUTO, 16:9.

## De dónde salen los números

**Velocidad máxima de giro.** RED Digital Cinema recomienda no panear más rápido que un ancho de
imagen cada 7 segundos, a 24 fps y obturador de 180°, para que el judder no moleste
([fuente](https://www.reddigitalcinema.com/red-101/camera-panning-speed)). En una órbita o un paneo el
fondo barre a la velocidad angular de la cámara, así que el límite es `FOV horizontal / 7` en grados
por segundo. `scripts/framing.py --lens 50` lo calcula:

| Focal | FOV horizontal | Máximo (°/s) |
| --- | --- | --- |
| 18 mm | 90.00° | 12.86 |
| 24 mm | 73.74° | 10.53 |
| 35 mm | 54.43° | 7.78 |
| 50 mm | 39.60° | 5.66 |
| 85 mm | 23.91° | 3.42 |
| 135 mm | 15.19° | 2.17 |

**El ease sube el pico.** Con dos claves Bézier (ease in/out por defecto de Blender) el pico es 1.5× el
promedio: medido en el F-curve del template `product_turntable`, 11.37°/s de pico contra 7.58°/s de
promedio. Para respetar el límite, el **promedio** tiene que quedar en 2/3 del máximo.

**Caso real de este repo.** El demo (`product_orbit`, 30° en 96 frames a 50 mm) promedia 7.5°/s y pica
en 11.4°/s: dos veces el límite de RED. El motion blur de 180° lo disimula en un producto sobre negro,
pero con fondo texturado se vería el judder. Para cumplir: ≥128 frames con movimiento lineal, o
≥191 frames con ease.

**Duraciones.** Salen de las reglas del propio `SKILL.md`: planos de 2–8 s y un hold de 1–2 s dentro de
esa duración. Donde no hay una cifra documentada, la tabla lo dice.

## Los once movimientos

Velocidades a 50 mm salvo que se indique; para otra focal usá la tabla de arriba.

| Movimiento | Duración | Velocidad (promedio) | Easing | Rig | Modo de falla |
| --- | --- | --- | --- | --- | --- |
| Órbita | 4–8 s + hold | ≤ 3.8°/s con ease (2/3 de 5.66) | Bézier in/out | Cámara hija de un pivot en el centro del bbox | Pivot en el origen del objeto: el sujeto se corre |
| Arco de revelado | 3–6 s + hold | ≤ 3.8°/s con ease | Ease-out largo, termina quieto | Pivot + target que entra en cuadro al final | El objeto revelado entra antes de que termine el arco |
| Turntable | 4–8 s, sin hold si es loop | Sin límite práctico para objetos chicos (ver nota 1) | Lineal | El objeto gira sobre un empty; la cámara quieta | Ease en un loop: salto en el corte |
| Dolly-in | 3–6 s + hold | Sin cifra documentada en m/s; juzgalo en el animatic | Ease-in corto, ease-out largo | Cámara sobre un riel (empty) que se traslada | Focal larga: el dolly no se lee, parece un zoom |
| Push-in | 2–5 s | Sin cifra documentada; más lento que el dolly | Ease in/out suave | Igual que dolly, recorrido corto | Terminar más cerca que la distancia mínima de foco del plano |
| Arco con push | 4–8 s + hold | Componente de giro ≤ 3.8°/s con ease | Bézier in/out, giro y avance desfasados 3–8 frames | Pivot que rota + cámara que avanza sobre su eje | Giro y avance arrancan juntos: se ve mecánico |
| Grúa | 4–8 s + hold | Si inclina la cámara, la inclinación cuenta como giro: ≤ 3.8°/s | Ease in/out | Pedestal (empty) que sube o baja, cámara con track-to | Horizonte que se inclina por apuntar a un target que no está a nivel |
| Parallax slide | 3–6 s | Fondo: ≤ 5.66°/s aparente; el primer plano puede ir más rápido | Lineal o ease muy suave | Traslación lateral, cámara sin rotar | Primer plano que cruza el cuadro en menos de 7 s y vibra |
| Rack focus | 1–2 s de cambio | No aplica (no hay movimiento) | Ease in/out sobre `focus_distance` | Objeto de foco separado (empty) que se mueve entre A y B | Foco animado por distancia numérica: se pierde si la cámara se mueve |
| Whip pan | Sin cifra documentada: lo que dure el blur legible | Viola la regla a propósito: el objetivo es el blur | Ease-in brusco, ease-out brusco | Rotación de la cámara, motion blur 180° obligatorio | Sin motion blur: se ve el salto entre frames |
| Hero hold | 1–2 s | 0 | Nada se mueve; solo microvariación de luz si hace falta | Cámara quieta, keys constantes | Un hold de 0.5 s se lee como error, no como pausa |

Nota 1, turntable: lo que cruza el cuadro es la superficie del objeto, no el fondo. Un punto a radio `r`
se mueve a `ω·r`; para que tarde 7 s en cruzar un cuadro de ancho `W`, `ω ≤ W / (7·r)`. En el template
(`r` ≈ 0.3 m, `W` = 3.74 m a 5.2 m y 50 mm) eso da 102°/s: el giro de 90° en 4 s (22.5°/s) queda lejos.

## Chequeo rápido

```bash
python3 scripts/framing.py --lens 50          # FOV y velocidad máxima
```

Después medí el pico real en el F-curve, no el promedio: con ease es 1.5× más alto.
