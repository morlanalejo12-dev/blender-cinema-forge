# Results: pack against control

The corridor pilot isolates the effect of the input framing. Bottle and lighthouse compare complete workflows, including the different prompts and inputs each workflow needs. Keep model version, duration, resolution, budget and seed (if available) fixed within each pair. Record settings before generating.

None of these have been generated yet. The table stays `TODO(human)` until they are, and
the conclusion below is written after, whichever way it goes.

| subject | model | credits | with pack | control | verdict |
| --- | --- | --- | --- | --- | --- |
| bottle | Seedance 2.5 reference-to-video | TODO(human) | TODO(human) | TODO(human) | TODO(human) |
| lighthouse | Kling image-to-video, pro | TODO(human) | TODO(human) | TODO(human) | TODO(human) |
| corridor | Higgsfield Camera Controls | TODO(human) | TODO(human) | TODO(human) | TODO(human) |

The packs cover product, landscape and interior. Start plates (640 px previews of `pack/start_0001.png`):

| bottle | lighthouse | corridor |
| --- | --- | --- |
| ![bottle start plate](bottle/plate.jpg) | ![lighthouse start plate](lighthouse/plate.jpg) | ![corridor start plate](corridor/plate.jpg) |

## Conclusion

TODO(human), after the six clips exist. Write which side won each pair and by how much, and
keep the pairs the pack lost.

## What is in a folder

Folders: [bottle](bottle/) ([pack](bottle/pack/)), [lighthouse](lighthouse/)
([pack](lighthouse/pack/)), [corridor](corridor/) ([pack](corridor/pack/)).

`pack/` contains the scene, plates and `submit.md`, the request for its model.
`notes.md` has model, preset, date, credits and a one-line verdict. `control.png` is the plain
image. `with-pack.mp4` and `control.mp4` stay out of Git (`*.mp4` is ignored); their contact
sheets (`with-pack_contact.jpg`, `control_contact.jpg`, four frames each) go in.

The bottle example includes the five-second motion guide, depth clip and mask. All three come from the bundled animated scene.

## Commands

Run from the repo root. `S=.claude/skills/blender-cinema/scripts`. The corridor includes both input plates. For the bottle and lighthouse, supply a licensed baseline image as `control.png` before running their workflow comparisons.

### bottle (Seedance 2.5, Higgsfield API)

1. Use the included [motion guide](bottle/pack/guide.mp4). To reproduce it, run `blender -b examples/results/bottle/pack/scene_move.blend -P $S/guide.py -- --out rebuilt/bottle --depth --mask`.
2. Review the [appearance frame](bottle/pack/look.png) against the brief before submitting. To reproduce it with the same camera, run `blender -b examples/results/bottle/pack/scene.blend -P examples/results/bottle/look.py -P $S/still.py -- --out rebuilt/look --shot bottle_look --engine cycles --samples 48 --long-edge 1280 --aspect 16:9`.
3. Host `pack/guide.mp4` and that frame at public URLs, then:
   `python3 $S/submit.py examples/results/bottle/pack --api --video-url URL --image-url URL`
   (needs `HF_API_KEY_ID` and `HF_API_KEY_SECRET`; without them, paste the curl in `pack/submit.md`).
4. `python3 $S/collect.py examples/results/bottle --job pack/job.json --as with-pack --wait`
5. Control: the same endpoint with `image_urls` set to the hosted `control.png`, no `video_urls`, and
   the prompt `a glass perfume bottle. The camera orbits slowly around the subject at a constant distance.`
   Download the clip, then `python3 $S/collect.py examples/results/bottle --file clip.mp4 --as control`.

### lighthouse (Kling, pro mode)

1. Upload `pack/start_0001.png` as the image and `pack/end_0120.png` as `image_tail`; paste the
   prompt and negative prompt from `pack/submit.md`. Length 5 s.
2. Control: `control.png` alone, prompt `a lighthouse on a sea cliff at sunset. The camera rises
   straight up.`, same length and mode.
3. `python3 $S/collect.py examples/results/lighthouse --file pack_clip.mp4 --as with-pack`, then the
   same with `--file control_clip.mp4 --as control`.

### corridor (Higgsfield Camera Controls)

1. Upload `pack/start_0001.png`, pick `Dolly In`, paste the prompt from `pack/submit.md`.
2. Control: upload the included [35 mm plate](corridor/control.png). Use the identical prompt, Dolly In preset, five-second duration and generation settings. The pack uses a [24 mm plate](corridor/pack/start_0001.png) from the same camera position. Record each criterion in the [trial notes](corridor/notes.md).
3. `python3 $S/collect.py examples/results/corridor --file pack_clip.mp4 --as with-pack`, then
   `--file control_clip.mp4 --as control`.

### Filling the table

Write date, credits and the verdict (`pack won`, `control won` or `tie`, plus one reason) in
each `notes.md`, then for each subject:

`python3 $S/collect.py examples/results/<subject> --readme examples/results/README.md`
