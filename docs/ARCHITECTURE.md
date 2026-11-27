# Arquitectura

MCP decide, CLI ejecuta. El MCP sirve para inspección y cambios chicos; `bpy` headless para volumen
y determinismo. Cada fase escribe un artefacto verificable en disco (`shotlist.json`, `qc/scene.json`,
frames, `qc/final.json`) para que el gate sea objetivo y no una opinión.

## Flujo de datos

brief → shotlist.json → validación → scene.blend → frames → qc → dist

## Por qué PNG por defecto

El EXR es lineal y no lleva el view transform: encodearlo directo pierde AgX. El default hornea el
transform en el render. El EXR multicapa queda para comp en Resolve o After Effects, con `-layer`
y cadena `zscale` en el encoder.

## Compatibilidad

`assets/blender_scene_skeleton.py` setea atributos con `hasattr` y prueba formatos en orden, porque
los nombres de pases y de enums cambian entre 4.2 y 5.x. Ver `COMPAT.md`.
