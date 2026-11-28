# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Semver.

## [Unreleased]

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
