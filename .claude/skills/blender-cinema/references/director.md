# Director mode

A shot built in stages, with a choice at every gate. Use it when the person cares how the result
looks, not only that it exists: "make it look like this", "something with intent", "not generic",
or any time a first plate came back bland. The fast path (`forge.py`) stays for a plate in a minute.

## Why

An LLM asked for a scene in one go gives the average scene: centred subject, even light, mid greys.
Designers do it in stages: reference, then composition in grey, then looks, then the real assets,
choosing between real alternatives at every step. Director mode is that process as commands, with
a measurement (`critic.py`) next to every option so the choice is informed, and a record
(`project.json`) of what was chosen and why.

## Stages and commands

| Stage | Command | Produces | The person decides |
| --- | --- | --- | --- |
| reference | `director.py init ... --ref a.jpg --north "..."` (or `director.py reference`) | `ref/reference.json`, palette, looks to try | what it should feel like |
| blockout | `director.py blockout --dir P` | 4 compositions in grey clay, `blockout/sheet.jpg` | framing and lens |
| looks | `director.py looks --dir P [--looks a,b,c,d]` | 4 looks on the chosen framing, `looks/sheet.jpg` | light, palette, atmosphere |
| build | `director.py build --dir P [--subject-file m.glb --credit "..."]` | the real subject in the chosen look, `build/compare.jpg` | does it match the reference |
| animate (optional) | `director.py animate --dir P --rig vehicle --path pass_by` | calm / normal / aggressive motion, grey preview with sound, `animate/sheet.jpg` | timing and energy |
| deliver | `director.py deliver --dir P --move orbit --model kling` (after animate: `deliver --dir P` or `--film`) | a pack (forge) in `deliver/`, or the rendered film with sound | (upload) |

After each stage: `director.py pick --dir P --stage <stage> --choice <id> --why "<reason>"`.
`skip --why` passes a stage on purpose; `pivot --what --why` records a change of plan.
`status` prints where the project is and the next command. `animate` is optional: left untouched
it is passed over; once it has candidates it gates like the others (`references/motion.md`). Re-running a stage replaces its
candidates and clears every later choice (a new composition invalidates the look chosen on the old one).

## How Claude runs it

1. **Ask for a reference first.** One to three images (film frames, photos, a moodboard) or one
   sentence. The images stay in `ref/` with a `.gitignore`: they are often someone else's frames.
2. **Run one stage, then stop.** Open the contact sheet (look at it: one image, not four), give
   the person a short read of each candidate in plain words, the critic's numbers and its favourite,
   and ask which one. Never pick for them; never run the next stage in the same turn unless they said
   "you choose" (then pick, and write that in `--why`).
3. **Write their reason in `--why`** in their words. Reasons are what make the next choice better.
4. **Use the notes.** Every critic note is a concrete change (move the key, cut the fill, change the
   background value). Offer to apply one when the person likes a candidate but it fails.
5. **Pivot instead of polishing.** If the hero looks wrong in the build (stiff, cheap, generated),
   say so and propose a swap (`pivot`, then `build --subject-file other.glb`). Composition, look and
   camera stay.

## Blockout compositions

`A` as built (the archetype's camera, the baseline to beat) · `B` low wide (24 mm, just above the
ground, subject on the left third) · `C` tele space (100 mm, small on the right third, negative
space) · `D` high three-quarter (35 mm from 35°, reads shape and footprint). Rendered as grey clay
at 640 px. The critic judges only separation and placement here: colour does not exist yet.

## Looks

Eight looks in `presets/lookdev/`: `high_key_soft`, `low_key_rim`, `golden_hour`, `blue_hour`,
`sodium_night`, `overcast_soft`, `backlit_haze`, `neon_split`. A look is a light rig (key, fill, rim),
a world and optional fog, placed relative to the camera and sized to the subject, so one look works
on any scene. It is lighting, not a grade: plates stay neutral and the video model gets light baked
into the image. `lookdev.py --list` shows when to use each one and when not.

Suggestions (`lookdev.py --suggest`) take the brief's words (English or Spanish) and the reference's
value, warmth and saturation, pick the best match, then the most *different* looks, and replace the
last with a wild card that contradicts the brief. Four versions of the same idea is not a choice.

A new look is a JSON file: `name`, `tags`, `use_when`, `avoid_when`, `world {color, strength}`,
`lights {key, fill, rim}` each with `type` (AREA or SUN), `kelvin` or `color`, `intensity` (1.0 =
the archetypes' key), `azimuth_deg` (0 camera side, 90 frame right, 180 behind), `elevation_deg`,
`softness` (light size / subject size), optional `fog {density (optical depth camera to subject),
color, anisotropy}` and `practicals {kelvin, intensity_x}`. `tests/test_director.py` validates them.

## The critic

`critic.py image --mask mask --reference reference.json` scores six terms from 0 (intent) to 1
(generic): tonal range, midtone mass, subject separation, modelling across the subject, colour idea
and default placement, weighted into `generic`. With a reference, `ref_match` compares palette
(Delta E), value histogram and warmth. `pass` = generic ≤ 0.45 and ref_match ≥ 0.5.

It is a heuristic calibrated on a small set of renders. It catches flat, beige, centred, evenly-lit
images reliably; it cannot tell a deliberate high-key or monochrome choice from a lazy one. Say that
when it disagrees with the person, and follow the person.

## Proxies, real assets and generated meshes

Blockout and looks run on the archetype's proxy subject: cheap and fast. The real model enters at
`build` through `asset_swap.py`: same footprint and floor contact, and the camera moves along its own
axis so the model fills the frame as the proxy did (lens, angle and third are kept). Every swap
writes a `CREDITS.md` line; without `--credit` it says UNKNOWN SOURCE until you fill it in.

Meshes from image-to-3D or text-to-3D (`--generated`) are good proxies and fine far away. As a
hero they read as soft and lumpy. When one fills more than 15% of the frame, `build` says so: use a
library or scanned model, or push it into the midground, out of focus or into motion.

## Files

```
P/project.json            stages, candidates, picks, reasons, history
P/brief.json              intake answers
P/ref/                    reference images (local only), reference.json, reference_sheet.jpg
P/versions/base.blend     the archetype scene with the proxy subject
P/blockout/<A-D>.blend    one per composition; <id>/start_0001.png, mask_0001.png; sheet.jpg
P/looks/<look>.blend      one per look, on the chosen composition; sheet.jpg
P/build/scene.blend       the chosen look with the real subject; plate/, compare.jpg, CREDITS.md
P/animate/<variant>/      scene.blend, scene.motion.json, guide.mp4, sound.wav, preview.mp4; sheet.jpg
P/deliver/<move>_<model>/ the forge pack (baked_reference after animate)
P/deliver/film/           <id>_<variant>.mp4 (deliver --film), frames/
```

Time on a laptop CPU (Cycles, measured in this repo's sandbox): blockout about 25 s, four looks about
40 s, build about 35 s, a Kling pair pack about 45 s; animate with three variants and sound about 40 s; a draft film
(50%, 16 samples, 4 s) about 5 minutes.
