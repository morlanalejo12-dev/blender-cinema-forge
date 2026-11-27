# Tutorial: tu primer plano en 8 pasos

De cero a un MP4 con QC en verde. Los comandos corren desde la raíz del repo. `S` es la carpeta
de la skill: `S=.claude/skills/blender-cinema`.

## 1. Requisitos

```bash
python3 $S/scripts/doctor.py --strict
```

**Deberías ver** `0 blocker(s)`: Blender 4.2+, ffmpeg, ffprobe y uv encontrados, disco libre.
Si falta algo, `prompts/install.md` lo instala con los gestores oficiales.

## 2. MCP

```bash
uvx mcp-for-blender install-addon
claude mcp add blender uvx mcp-for-blender
```

En Blender: `Edit > Preferences > Add-ons` → **Interface: MCP for Blender**. El servidor arranca solo.

**Deberías ver** `[OK] mcp_port: listening on 9876` al repetir el paso 1. Solo en `localhost`
(ver `SECURITY.md`).

## 3. Brief

Partí de un template o del modelo vacío:

```bash
cp $S/templates/product_turntable/project.json project.json
```

**Deberías ver** duración, aspecto, fps, motor y presupuesto de GPU llenos. Si el usuario no los
dio: 6 s, 16:9, 24 fps, y se dice que es un supuesto.

## 4. Shotlist y `plan.py`

```bash
cp $S/templates/product_turntable/shotlist.json shotlist.json
python3 $S/scripts/plan.py shotlist.json
```

**Deberías ver** `shots 4  duration 12.00s`, el porcentaje de presupuesto usado y `0 issue(s)`.
Dos planos seguidos con la misma lente y movimiento, o dos fijos seguidos, salen como `[lint]`.
Gate G1: no se toca geometría hasta que esto pasa.

## 5. Animatic

```bash
blender -b --factory-startup -P $S/templates/product_turntable/scene.py -- --out scene.blend
python3 $S/scripts/apply_preset.py --scene scene.blend --camera product_orbit --target BOTTLE --animate
blender -b scene.blend -P $S/scripts/render_sequence.py -- --out renders/S010_px --shot S010 --proxy
python3 $S/scripts/encode_delivery.py --frames renders/S010_px --out dist --name animatic --animatic
```

**Deberías ver** `dist/animatic.mp4` a 33% de resolución, 16 muestras, en pocos minutos. Se juzga
ritmo y encuadre, no materiales. Gate G2: el usuario aprueba el animatic.

## 6. Blockout y lookdev

```bash
python3 $S/scripts/apply_preset.py --scene scene.blend --look clean_commercial
blender -b scene.blend -P $S/scripts/render_sequence.py -- --out renders/test --shot S010 --start 48 --end 48 --percent 50 --samples 32
```

**Deberías ver** un frame de prueba con proporciones reales, AgX, luz de tres puntos. Compará con la
referencia lado a lado. Recetas en `$S/cookbook/`.

## 7. Render y color

```bash
blender -b scene.blend -P $S/scripts/validate_scene.py -- --json qc/scene.json --final
blender -b scene.blend -P $S/scripts/render_sequence.py -- --out renders/S010 --shot S010 --format dpx
```

**Deberías ver** `0 blocker(s)` en la validación y después `frame N ok  avg Xs  eta Ymin`. El render
se reanuda solo si se corta. Master DPX 10-bit con AgX horneado; EXR multicapa solo para comp
(`--format exr-multilayer`). Gate G3.

## 8. QC y entrega

```bash
python3 $S/scripts/encode_delivery.py --frames renders/S010 --audio audio/mix.wav --out dist --name film
python3 $S/scripts/qc_report.py --video dist/film.mp4 --expect-fps 24 --json qc/final.json
```

**Deberías ver** `film_master.mov` (ProRes 422 HQ), `film.mp4`, `film.webm`, `film_contact.jpg` y
`0 blocker(s)` con LUFS cerca de −14. Gate G4: entregá rutas, duraciones, tamaños y la lectura LUFS.

## Qué mirar cuando algo sale mal

| Síntoma | Mirá primero |
| --- | --- |
| `doctor` con BLOCKER | El binario está en PATH y responde `--version` |
| Render negro | `scene.camera`, `clip_end`, fuerza del world |
| Video oscuro o lavado | Encodeaste EXR lineal; usá DPX o PNG |
| `enum ... not found` | Blender 5.x: `media_type` antes de `file_format` (ya lo hace el renderer) |
| Frames que no aparecen | `encode_delivery` deriva el patrón del primer archivo: un prefijo por carpeta |
| LUFS fuera de rango | La mezcla, no el encoder: master a −14 LUFS, true peak −1 dBTP |
| Todo lo demás | `bash $S/scripts/selfcheck.sh` y `$S/references/troubleshooting.md` |
