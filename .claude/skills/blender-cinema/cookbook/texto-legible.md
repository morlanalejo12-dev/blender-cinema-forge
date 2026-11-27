# Texto en pantalla legible

## Objetivo

Que el texto 3D o el título se lea en el móvil, en el H.264 comprimido y en los primeros 12 frames.

## Shotlist mínimo

| id | frames | lente | movimiento | qué |
| --- | --- | --- | --- | --- |
| S010 | 72 | 50 | push_in | Título entra en foco |
| S020 | 48 | 35 | static | Título sostenido, sin movimiento |

## Preset

Look `clean_commercial`; cámara frontal sin órbita.

## Ajustes clave

- Altura mínima del texto: 5% del alto de cuadro (54 px a 1080p).
- Sostené el texto al menos 1.5 s + 0.3 s por palabra antes de cortar.
- Contraste: diferencia de luminancia ≥ 40% contra el fondo; si no alcanza, sombra o caja.
- Extrusión 2–5% de la altura de la letra y bevel chico: el canto atrapa luz.
- Motion blur apagado en el texto si se mueve rápido hacia la cámara.
- Margen de seguridad: 5% a cada lado (title safe).

## Errores típicos

- DOF que deja el texto blando en el frame de lectura.
- Texto blanco puro sobre cielo claro: desaparece en AgX.
- Fuente fina a 720p: los trazos se pierden en la compresión.

## Criterio de terminado

Se lee en el contact sheet a 480 px de ancho y en el MP4 a 50% de zoom.
