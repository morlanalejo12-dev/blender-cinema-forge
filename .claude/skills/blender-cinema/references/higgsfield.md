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

`presets/higgsfield_map.json`, relevado el **2026-11-28** de las tiles públicas de
<https://higgsfield.ai/camera-controls> (página en inglés, 67 presets, sin login). Cinema Studio no fue
accesible (redirige a `/generate`, "available on desktop only"): nada sale de ahí. **Los catálogos
cambian**: reverificá los nombres antes de confiar en el mapa y actualizá `verified_at`.

**Nunca dos movimientos.** Si la placa trae la cámara animada (par `start`/`end` de un movimiento
`baked_move`), el preset va en sostén y el prompt describe solo el sujeto. Si la placa es estática,
el preset es el que mueve y el prompt no describe cámara. `pack_shot.py` aplica esta regla solo.

El sostén verificado es **`Static`**: "Hold" no existe en la página. `hold_presets` en el mapa lo lista.

| Nuestro | Preset real (Camera Controls) | Aire requerido | `applies_when` |
| --- | --- | --- | --- |
| orbit | 360 Orbit | bajo | `baked_move` |
| dolly_in | Dolly In | alto al frente | `baked_move` |
| dolly_out | Dolly Out | alto en bordes | `baked_move` |
| crash_zoom_in | Crash Zoom In | alto en bordes | `baked_move` |
| crane_up / crane_down | Crane Up / Crane Down | alto arriba / abajo | `baked_move` |
| fpv | FPV Drone | alto general | `static_plate` |
| bullet_time | Bullet Time | bajo | `static_plate` |
| turntable | Lazy Susan | bajo | `baked_move` |
| pov | Object POV ("POV" no existe; es la vista de un objeto) | bajo | `baked_move` |
| pan_left / pan_right | Pan Left / Pan Right | alto lateral | `static_plate` |
| truck_left / truck_right | Dolly Left / Dolly Right (así llama Higgsfield al lateral) | alto lateral | `baked_move` |
| static | Static | bajo | `static_plate` |
| rack_focus | Focus Change | bajo | `baked_move` |
| parallax_slide | ninguno: `prompt_only`, el movimiento va en el prompt | alto lateral | `static_plate` |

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

El lint mide el **centro** (70% × 70%), así que un fondo negro intencional no lo castiga; el clipping se
mide en el cuadro entero. Perfiles: `plate` (YAVG ≥ 40, ≤ 10% aplastado, ≤ 3% clip), `clay` (30 / 35% /
3%) y `packshot` (15 / 70% / 6%, fondo negro intencional).

`product_turntable` con `--profile packshot` fallaba por poco (70–73% aplastado en el centro). Se arregló
el render, no el umbral: piso 0.003 → 0.012, plato 0.02 → 0.05 y luz trasera 4 → 8 W. Ahora pasa con
53–56% aplastado y 0% de clipping.
