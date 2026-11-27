# Render

## Motor
Cycles para final. EEVEE Next solo previz o deadline imposible. Nunca mezclar motores en un film.

## Muestras
Hero 256–512, medio 128, fondo 64. Denoise OIDN con albedo y normal. Adaptive threshold 0.02.

## Clamping
`sample_clamp_indirect` 10, `blur_glossy` 0.5, `max_bounces` 8. Fireflies residuales se limpian en
comp, no subiendo muestras.

## Salida
Default: PNG 16-bit con AgX horneado, listo para encoder. Composición: `--format exr-multilayer`,
16-bit, pases beauty, diffuse, glossy, transmission, emission, mist, cryptomatte, denoise.
El encoder aplica el transform lineal→BT.709 con `zscale` y `tonemap`; nunca entregues EXR lineal
sin transformar.

## GPU
OptiX (NVIDIA), HIP (AMD), Metal (Apple). `blender -b --factory-startup` para evitar addons rotos.
4K con 8 bounces pide 8 GB+ de VRAM.

## Reanudación
`render_sequence.py` saltea frames existentes. Nunca borres una secuencia a medias.

## Presupuesto
Medí 1 frame antes del final. `minutos = tiempo_frame * frames / 60`. Si excede, bajá muestras de
fondo, no la resolución final.
