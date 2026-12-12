# Plates for image-to-video (Higgsfield and similar)

The Blender render is the **plate**: the keyframe the video model animates. The model amplifies
everything it finds in the image, so the plate has to be clean, neutral and leave margin for the move.

## Flow

```bash
# 0. brief and scene
python3 scripts/intake.py --out brief.json
python3 scripts/build_scene.py --archetype product_void --brief brief.json --out scene.blend
# 1. start plate (or a start/end pair) and the subject mask
blender -b scene.blend -P scripts/still.py -- --out packs/S010 --shot S010 --target plate --mask
# colour-free variant to test motion: --target clay   · conditioning passes: --target control
# start/end pair: --pair (start_#### at frame_start, end_#### at frame_end)

# 2. plate QC
python3 scripts/plate_lint.py packs/S010/start_0001.png --profile plate --move dolly_out

# 3. pack ready to upload
python3 scripts/pack_shot.py --dir packs/S010 --move orbit \
  --subject "a rectangular glass perfume bottle with a gold cap" --keep "shape, cap, FORGE label, lighting"
```

The pack holds the plate(s), the mask, `prompt.txt`, `preset.txt`, `negative.txt`, `README.md` and
`still.json`. A finished film (`render_sequence.py` + `encode_delivery.py`) is made only on request.

## Targets

| Target | What it is | When |
| --- | --- | --- |
| `plate` | AgX without a look, exposure 0, no compositor: no baked grain, vignette or glare | Default: the plate you upload |
| `clay` | Same render with a mid-grey (0.18) view-layer override and white lights; the `.blend` is untouched | Test motion and shape without materials distracting the model |
| `control` | 32-bit multilayer EXR with Z, normal, mist and object index | Conditioning (depth, normals, masks) |
| `--mask` | `mask_####.png`: objects named `SUBJECT*` in white on black, everything else held out | Any model that takes a subject mask |

Accepted aspects: 16:9, 9:16, 1:1, 4:5, 2.39:1, 21:9. Long edge 2048 by default (`--long-edge`).

## Motion presets

`presets/higgsfield_map.json`, surveyed on **2026-11-28** from the public tiles of
<https://higgsfield.ai/camera-controls> (English page, 67 presets, no login). Cinema Studio was not
accessible (it redirects to `/generate`, "available on desktop only"): nothing comes from it.
**Catalogs change**: re-verify the names before trusting the map and update `verified_at`.

**Never two moves.** If the plate carries the camera move (a `start`/`end` pair of a `baked_move`),
the preset only holds and the prompt describes the subject. If the plate is still, the preset makes
the move and the prompt does not describe the camera. `pack_shot.py` applies this rule by itself.

The verified hold is **`Static`**: "Hold" does not exist on the page. `hold_presets` in the map lists it.

| Ours | Real preset (Camera Controls) | Margin needed | `applies_when` |
| --- | --- | --- | --- |
| orbit | 360 Orbit | low | `baked_move` |
| dolly_in | Dolly In | high in front | `baked_move` |
| dolly_out | Dolly Out | high at the edges | `baked_move` |
| crash_zoom_in | Crash Zoom In | high at the edges | `baked_move` |
| crane_up / crane_down | Crane Up / Crane Down | high above / below | `baked_move` |
| fpv | FPV Drone | high everywhere | `static_plate` |
| bullet_time | Bullet Time | low | `static_plate` |
| camera_turntable | 360 Orbit | low | `baked_move` |
| subject_turntable | Lazy Susan | low | `baked_move` |
| pov | Object POV ("POV" does not exist; this is an object's view) | low | `baked_move` |
| pan_left / pan_right | Pan Left / Pan Right | high on the side | `static_plate` |
| truck_left / truck_right | Dolly Left / Dolly Right (Higgsfield's name for the lateral move) | high on the side | `baked_move` |
| static | Static | low | `static_plate` |
| rack_focus | Focus Change | low | `baked_move` |
| parallax_slide | none: `prompt_only`, the move goes in the prompt | high on the side | `static_plate` |

## Prompt formula

`pack_shot.py` writes it in this order, with no style adjectives (the style is already in the image):

1. Subject and action, in plain words.
2. Camera direction (omitted when the pair already carries the move).
3. List visible features to preserve. Include text or branding when specified in the brief.
4. Speed in words (slow / moderate / fast).
5. `Preserve the physical proportions of the subject throughout the shot.`

## What to lock and what to leave

- **Locked in the plate**: shape, text, logos, light direction, framing of the hero frame.
- **Left to the model**: grain, bloom, vignette, motion blur, particles, smoke. Bake them in and the
  model amplifies them or makes them boil.

## Typical failures and how the render prevents them

| Failure | Cause in the plate | Prevention |
| --- | --- | --- |
| Subject morphing | Ambiguous silhouette, low local contrast | Rim light or a separating background; ≥ 0.25 value between layers in `build_scene.py`; `plate_lint` warns if `YHIGH − YLOW` < 30 |
| Edge warping | Subject touching the edge on an exit move | 8% clear margin on `dolly_out`, `crash_zoom_in`, `crane_up` (`plate_lint --move`) |
| Camera drift | Ambiguous perspective, tilted horizon | Level horizon, one clear vanishing line |
| Label change | Small or low-contrast text | Text ≥ 5% of the height, strong contrast; name it in "keep identical" |
| Flicker | Crushed blacks, clipped highlights, low-sample noise | Profile thresholds below, denoise |

## Lint profiles and a real case

The lint measures levels in the **centre** (70% × 70%), so an intentional black background is not
punished; clipping is measured on the whole frame. Profiles: `plate` (YAVG ≥ 40, ≤ 10% crushed, ≤ 3%
clipped), `clay` (30 / 35% / 3%) and `packshot` (15 / 70% / 6%, intentional black background).

`product_turntable` with `--profile packshot` failed by a hair (70–73% crushed in the centre). The
render was fixed, not the threshold: floor 0.003 → 0.012, plinth 0.02 → 0.05 and back light 4 → 8 W.
It now passes with 53–56% crushed and 0% clipping.
