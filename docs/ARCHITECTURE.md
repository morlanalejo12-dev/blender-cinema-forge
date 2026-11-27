# Arquitectura

MCP decide, CLI ejecuta. El MCP sirve para inspección y cambios chicos; `bpy` headless para volumen
y determinismo. Cada fase escribe un artefacto verificable en disco (`shotlist.json`, `qc/scene.json`,
frames, `qc/final.json`) para que el gate sea objetivo y no una opinión.

## Flujo de datos

brief → shotlist.json → validación → scene.blend → frames → qc → dist

## Color: DPX master, EXR para comp

El EXR es lineal y no lleva el view transform: encodearlo directo pierde AgX. El master es DPX
10-bit con AgX horneado por Blender, y el encoder solo convierte RGB→YUV BT.709. PNG 16-bit sigue
el mismo camino para revisión. El EXR multicapa queda para comp en Resolve o After Effects; si se
encodea directo, el encoder lee la capa `ViewLayer.Combined` y aplica un tonemap aproximado.

## Compatibilidad

`assets/blender_scene_skeleton.py` setea atributos con `hasattr` y prueba formatos en orden, porque
los nombres de pases y de enums cambian entre 4.2 y 5.x. Ver `COMPAT.md`.
