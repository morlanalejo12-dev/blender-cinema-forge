# Render

## Motor

Cycles para final. EEVEE Next solo previz o deadline imposible. Nunca mezclar motores en un film.

## Muestras

Hero 256–512, medio 128, fondo 64. Denoise OIDN con albedo y normal. Adaptive threshold 0.02.

## Clamping

`sample_clamp_indirect` 10, `blur_glossy` 0.5, `max_bounces` 8. Fireflies residuales se limpian en
comp, no subiendo muestras.

## Salida

Master: `--format dpx`, DPX 10-bit con AgX horneado; el encoder solo convierte RGB→YUV BT.709.
Revisión: PNG 16-bit (default), mismo camino. Composición: `--format exr-multilayer`, pases
beauty, diffuse, glossy, transmission, emission, mist, cryptomatte. El EXR es lineal: el encoder
aplica un tonemap hable aproximado (no es AgX). Para entregar, DPX; el EXR es para comp.

## GPU

OptiX (NVIDIA), HIP (AMD), Metal (Apple). `blender -b --factory-startup` para evitar addons rotos.
4K con 8 bounces pide 8 GB+ de VRAM.

## Reanudación

`render_sequence.py` saltea frames existentes. Nunca borres una secuencia a medias.

## Presupuesto

Medí 1 frame antes del final. `minutos = tiempo_frame * frames / 60`. Si excede, bajá muestras de
fondo, no la resolución final.
