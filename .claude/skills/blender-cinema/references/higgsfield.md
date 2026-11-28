# Placas para imagen-a-video (Higgsfield y similares)

El render de Blender es la **placa**: el keyframe que el modelo de video anima. El modelo amplifica
todo lo que encuentra en la imagen, así que la placa tiene que ser limpia, neutra y con aire.

## Flujo

```bash
# 1. placa (o par A/B) desde la escena aprobada
blender -b scene.blend -P scripts/still.py -- --out packs/S010 --shot S010 --target plate --aspect 16:9
# variante sin color, para probar movimiento: --target clay   · para condicionamiento: --target control
# par inicio/fin: --pair (start_#### en frame_start, end_#### en frame_end)

# 2. QC de la placa
python3 scripts/plate_lint.py packs/S010/start_0001.png --move dolly_out

# 3. pack listo para subir
python3 scripts/pack_shot.py --dir packs/S010 --move orbit \
  --subject "a rectangular glass perfume bottle with a gold cap" --keep "shape, cap, FORGE label, lighting"
```

El pack trae la placa, `prompt.txt`, `preset.txt`, `negative.txt`, `README.md` y `still.json`.
Un film terminado (`render_sequence.py` + `encode_delivery.py`) se hace solo si el usuario lo pide.

## Targets

| Target | Qué es | Cuándo |
| --- | --- | --- |
| `plate` | AgX sin look, exposición 0, sin compositor: sin grano, viñeta ni glare horneados | Default: la placa que se sube |
| `clay` | Mismo render con override gris medio (0.18) en el view layer y luces blancas; no toca el `.blend` | Probar movimiento y forma sin que el modelo se distraiga con materiales |
| `control` | EXR multicapa 32-bit con Z, normal, mist y object index | Condicionamiento (profundidad, normales, máscaras) |

Aspectos aceptados: 16:9, 9:16, 1:1, 4:5, 2.39:1, 21:9. Lado largo 2048 por defecto (`--long-edge`).

## Presets de movimiento

`presets/higgsfield_map.json` mapea cada movimiento de la skill a un preset **sugerido**. Ninguno está
verificado contra la UI: Higgsfield tiene dos librerías (Camera Controls y Cinema Studio) con nombres
distintos que cambian, y una búsqueda en el catálogo del conector (2026-11-28) no devolvió presets de
cámara. Confirmá el nombre en la UI y cambiá `verified` a `true` en el mapa cuando lo hagas.

| Nuestro | Preset sugerido (sin verificar) | Aire requerido |
| --- | --- | --- |
| orbit | 360 Orbit | bajo |
| dolly_in | Dolly In | alto al frente |
| dolly_out | Dolly Out | alto en bordes |
| crash_zoom_in | Crash Zoom In | alto en bordes |
| crane_up | Crane Up | alto arriba |
| fpv | FPV Drone | alto general |
| bullet_time | Bullet Time | bajo |
| turntable | Lazy Susan | bajo |
| pov | POV | bajo |
| pan_left / pan_right | Pan Left / Pan Right | alto lateral |
| static, crane_down, truck_left/right, rack_focus | ninguno: placa estática y movimiento en el prompt | según el movimiento |

## Fórmula de prompt

`pack_shot.py` la escribe sola, en este orden y sin adjetivos de estilo (el estilo ya está en la imagen):

1. Sujeto y acción, en palabras llanas.
2. Dirección del movimiento de cámara.
3. Qué debe quedar idéntico: geometría, label, logo, luz.
4. Velocidad en palabras (slow / moderate / fast).
5. `No change of scale of the subject.`

## Qué dejar fijo y qué soltar

- **Fijo en la placa**: forma, texto, logos, dirección de la luz, encuadre del frame héroe.
- **Suelto para el modelo**: grano, bloom, viñeta, motion blur, partículas, humo. Si los horneás, el modelo
  los amplifica o los hace hervir.

## Fallas típicas y cómo prevenirlas desde el render

| Falla | Causa en la placa | Prevención |
| --- | --- | --- |
| Morphing del sujeto | Silueta ambigua, poco contraste local | Rim o fondo que separe; `plate_lint` avisa si `YHIGH − YLOW` < 30 |
| Warping en bordes | Sujeto pegado al borde en un movimiento de salida | 8% de margen libre en `dolly_out`, `crash_zoom_in`, `crane_up` (`plate_lint --move`) |
| Drift de cámara | Placa con perspectiva ambigua, horizonte torcido | Horizonte nivelado, una sola línea de fuga clara |
| Cambio de label | Texto chico o de bajo contraste | Texto ≥ 5% del alto, contraste fuerte; nombralo en "keep identical" |
| Flicker | Negros aplastados, altas clipeadas, ruido de pocas muestras | YAVG 40–215, sin YMIN < 6 masivo, YMAX ≤ 252, denoise |

## Caso real: el template de producto

`product_turntable` sobre negro **falla** como placa: YAVG 26.8, 64% de píxeles bajo 20 y altas en
255 (target `plate`); en `clay`, 38% bajo 20 por el fondo negro. Es el diseño del template (packshot
sobre negro), no un bug del lint. Para usarlo como placa: subí el world a un gris oscuro o levantá el
piso, y bajá las luces especulares hasta que `plate_lint` pase.
