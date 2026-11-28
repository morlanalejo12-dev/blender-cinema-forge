# Perspectiva forzada y encuadre

Todo en `scripts/framing.py` (puro Python, testeado en `tests/test_framing.py`). Distancias en metros,
focales y sensores en mm.

## Exageración de perspectiva

Un objeto que está `δ` metros más cerca que una referencia a distancia `D` se ve escalado:

```text
E = D / (D − δ)
```

A 10 m, algo 1 m más cerca se ve 1.111× (11% más grande). A 2 m, el mismo metro da 2×. Por eso un gran
angular cerca exagera y un tele lejos aplana: la focal no cambia `E`, la distancia sí.

## Dolly zoom

Para que el sujeto mantenga el tamaño mientras la cámara pasa de `D₁` a `D₂`:

```text
f₂ = f₁ · D₂ / D₁
```

50 mm a 4 m pasa a 25 mm a 2 m. Animá la focal y la distancia con la misma curva, o el sujeto respira.

## FOV ↔ mm

```text
FOV = 2 · atan(sensor / (2 · f))        f = sensor / (2 · tan(FOV / 2))
```

Con 36 mm de ancho: 50 mm = 39.60° horizontales. El sensor que importa es el del eje que medís.

## El error del sensor vertical

Con `sensor_fit` en AUTO u HORIZONTAL y un cuadro apaisado, Blender ajusta `sensor_width` al ancho de la
imagen. El sensor vertical real es:

```text
sensor_vertical = sensor_width × res_y / res_x      # 36 × 1080 / 1920 = 20.25 mm
```

**No** es `sensor_height` (24 mm por defecto): ese valor solo se usa con ajuste VERTICAL. Si calculás la
distancia con 24 mm, el sujeto sale 24 / 20.25 = **18.5% más grande** de lo pedido, y nada falla ni avisa.

Verificado en Blender 5.2.2: `camera.view_frame()` con 50 mm, AUTO y 1920×1080 da 20.2500 mm verticales.

## Distancia para un encuadre

```text
distancia = (altura_sujeto / fill) × f / sensor_vertical
```

0.25 m al 72% del alto, 85 mm, 1920×1080: 1.4575 m.

`apply_preset.py --subject OBJ --fill 0.6` usa esta fórmula con la altura del bounding box del objeto y
coloca la cámara a esa distancia **3D** del target, compensando la altura del preset.

**Límite medido.** La fórmula es exacta para un sujeto plano frente a cámara. Un sujeto con profundidad
proyecta más grande, porque su cara delantera está más cerca: en el template `product_turntable` (frasco
de 0.88 m de alto y 0.34 m de profundidad, cámara 0.55 m por encima del centro), pedido 72%, medido 75.9%.
Para objetos profundos, pedí un `fill` 5% menor o medí con `world_to_camera_view` y corregí.
