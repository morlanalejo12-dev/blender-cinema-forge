# Product on black

## Goal

Luxury packshot: the product floats in black, edges are drawn with light and the material reads
without dirty reflections.

## Minimal shotlist

| id | frames | lens | move | what |
| --- | --- | --- | --- | --- |
| S010 | 96 | 50 | orbit_clean | 30° orbit while the plinth turns |
| S020 | 72 | 100 | push_in | Macro of the logo |

## Preset

`templates/product_turntable/` + camera `product_orbit` + look `clean_commercial`, or the simple
`product_void` archetype for a plate.

```bash
blender -b --factory-startup -P templates/product_turntable/scene.py -- --out scene.blend
python3 scripts/apply_preset.py --scene scene.blend --camera product_orbit --look clean_commercial --target BOTTLE --animate
```

## Key settings

- World almost black (0.004), never pure 0: the floor needs something to reflect.
- Thin strip lights on the sides for the glass edges; with **light linking** they only light the product.
- A back light with `visible_camera = False` and low radiance (about 1): the liquid glows without the panel showing.
- Caustics off, `transmission_bounces` 8, OIDN.
- As a plate: `plate_lint.py --profile packshot` (intentional black background).

## Typical mistakes

- Light pools on the floor: lights without light linking, or a misused `spread`.
- A white back panel through the glass: radiance above 1; lower the power, not the size.
- An unreadable logo: depth of field too open; f/4 for a whole bottle.

## Definition of done

Continuous glass edges, logo readable at 720p, nothing clipped except the metal specular, black
background without banding in the H.264, and `plate_lint` passing with `packshot`.
