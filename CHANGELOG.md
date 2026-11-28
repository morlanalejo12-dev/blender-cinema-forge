# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Semver.

## [Unreleased]

## [1.2.1] - 2026-11-28

### Fixed

- `plate_lint.py` mide niveles en el centro 70% × 70% y el clipping en el cuadro entero; perfiles
  `plate`, `clay` y `packshot`. Un fondo negro intencional ya no da falso negativo.
- `product_turntable`: piso, plato y luz trasera levantados para que la placa pase `packshot`.

### Changed

- `presets/higgsfield_map.json`: 16 nombres verificados en higgsfield.ai/camera-controls con fuente,
  librería y fecha; `POV` pasa a `Object POV`; `parallax_slide` queda `prompt_only`.
- `pack_shot.py --profile`. Galería con placa clay, placa neutra y resultado graduado; README encabezado
  por imagen-a-video y ProRes como salida opcional.

## [1.2.0] - 2026-11-28

### Added

- `scripts/still.py`: placas de keyframe `plate`, `clay` y `control`, aspectos de video, par A/B, `still.json`.
- `scripts/plate_lint.py`: QC de placa con ffmpeg (aspecto, lado largo, YAVG/YMIN/YMAX, contraste, aire).
- `scripts/pack_shot.py`: pack para imagen-a-video con prompt, preset, negativo y README.
- `presets/higgsfield_map.json` y `references/higgsfield.md`; presets marcados como sin verificar.
- Selfcheck: placa clay 16:9, plate_lint y pack_shot.

### Changed

- El entregable por defecto es una placa, no un film: Fase 8 "Keyframe plates", Fase 12 "Delivery pack".
- README y landing reposicionados hacia imagen-a-video; ProRes deja de ser protagonista.

## [1.1.0] - 2026-11-28

### Added

- `references/camera-moves.md` y `references/forced-perspective.md` con reglas de oficio y matematica.
- `scripts/framing.py` con solver de encuadre, FOV y dolly zoom; tests exactos.
- Soporte documentado del MCP oficial de Blender Lab junto al de ahujasid.
- `apply_preset.py --subject/--fill` usa el solver.
- `doctor.py` reporta el backend MCP (`BLENDER_MCP_BACKEND`).

### Changed

- README: seccion de limites honestos y enlace a COMPAT.

## [1.0.2] - 2026-11-27

### Fixed

- Capa EXR correcta (`ViewLayer.Combined`) y cadena de color con entrada declarada.
- `pix_fmt` del contact sheet; `validate_scene.py` reescrito.

### Added

- DPX 10-bit como master con AgX horneado.
- `plan.py`, presets, templates, cookbook, tutorial, selfcheck de ambos caminos.
