# Look development and lighting

## PBR

Measured albedo, never library grey. Roughness with variation, not constant. Correct IOR per material
(water 1.33, glass 1.5, skin 1.4, metals by conductivity). Subtle normals: if the relief reads at
delivery size, it is overdone. Simple scenes skip all of this on purpose: flat albedo, see `build_scene.py`.

## Light

Three-point minimum: a motivated key, fill from a bounce or an area, a rim for separation. The key
sets direction; the fill never contradicts it. Practicals visible in frame exist as geometry with real
emission.

## HDRI

One per set. Rotate it so the sun matches the key. Strength 0.3–1.0; if you have to push it to see
anything, the problem is the lights, not the HDRI.

## Quality control

False-colour pass: nothing clipped on the subject. Histogram without a spike at either end. Shadows
with detail, not flat black. Mirrors with something to reflect. For plates, `plate_lint.py` checks
levels in the centre of the frame.

## Mistakes

Midday HDRI for a night scene, rim brighter than the key, emission without geometry, f/1.4 depth of
field on a wide shot.
