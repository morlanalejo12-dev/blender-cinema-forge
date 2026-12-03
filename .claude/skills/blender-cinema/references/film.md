# A finished film in Blender

Only when the user asks for a film rendered in Blender. Intake, scene, framing and plates are the
same as in `references/plates.md` (gates G1 to G3); this file adds the rest.

## 1. Shotlist

For a multi-shot film, write `shotlist.json` against `assets/shotlist.schema.json` and lint it:

```bash
python3 scripts/plan.py shotlist.json   # same lens+move twice, two statics in a row, budget
```

One shot = one camera setup = one idea, 2–8 s each. A single plate needs no shotlist.

## 2. Look development

Per material: measured albedo, roughness map, subtle normal, correct IOR (`references/lookdev-lighting.md`).
HDRI for ambient plus at least one motivated key. Never Filmic on new work.

## 3. Animation

- Ease in AND out on camera moves; linear only for turntables and loops.
- Speeds, holds and rigs per move: `references/camera-moves.md`. Pan/orbit ≤ HFOV/7 deg/s
  (5.66 at 50 mm); with easing the peak is 1.5× the average.
- Check arcs in the graph editor, not the viewport.

## 4. Lighting

Three-point minimum: key (motivated), fill (bounce or area), rim (separation). Practicals visible in
frame exist as geometry. Watch clipping in the false-colour pass.

## 5. Render

Only when the user asks for a finished film, render the sequence:

```bash
blender -b scene.blend -P scripts/validate_scene.py -- --json qc/scene.json --final
blender -b scene.blend -P scripts/render_sequence.py -- --shot S010 --out renders/S010 --format dpx
```

Samples 256+ hero, 128 mid, 64 background, OIDN on. Master `--format dpx` (10-bit, AgX baked); comp
`--format exr-multilayer`. Resume is automatic; never delete a half-rendered sequence.

## 6. Compositing

Blender compositor or Resolve. Order: denoise → grade → bloom/glare → lens dirt → grain → vignette.

## 7. Sound

Per `references/sound-design.md`. Master to −14 LUFS integrated, true peak ≤ −1 dBTP.

## 8. QC

```bash
python3 scripts/qc_report.py --video dist/film.mp4 --expect-fps 24 --json qc/final.json
```

Blockers: black frames, frozen segments, res/fps mismatch, LUFS off by > 2. Fix and re-encode.

## 9. Delivery (gate G4)

Only for a finished film (on request): `scripts/encode_delivery.py` writes ProRes 422 HQ, H.264, WebM
and a contact sheet. Report exact paths, durations, sizes and the LUFS reading.
