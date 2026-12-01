# Results: pack against control

Each subject is generated twice with the same model, prompt and length. Once from the pack
(`pack/`), once from a plain image of the same subject (`control.png`) with the camera move
written in the prompt. Nothing else changes, so the difference is what the pack adds.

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

`pack/` is the whole pack as forge wrote it, with `submit.md`, the request for its model.
`notes.md` has model, preset, date, credits and a one-line verdict. `control.png` is the plain
image. `with-pack.mp4` and `control.mp4` stay out of Git (`*.mp4` is ignored); their contact
sheets (`with-pack_contact.jpg`, `control_contact.jpg`, four frames each) go in.

The `.mp4` files of the bottle pack (`guide.mp4`, `depth.mp4`, `mask.mp4`) are ignored too.
Rebuild them with step 1 below.

## Commands

Run from the repo root. `S=.claude/skills/blender-cinema/scripts`. Put a `control.png` in each
folder first: a photo or a licensed image of the same subject, the one you would upload
without this tool.

### bottle (Seedance 2.5, Higgsfield API)

1. `python3 $S/forge.py --subject "a glass perfume bottle" --purpose packshot --move orbit --model reference --out examples/results/bottle/pack`
2. Make a photoreal version of `pack/start_0001.png` that keeps the framing (Nano Banana Pro or any image model).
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
2. Control: `control.png` with the same preset and the same prompt.
3. `python3 $S/collect.py examples/results/corridor --file pack_clip.mp4 --as with-pack`, then
   `--file control_clip.mp4 --as control`.

### Filling the table

Write date, credits and the verdict (`pack won`, `control won` or `tie`, plus one reason) in
each `notes.md`, then for each subject:

`python3 $S/collect.py examples/results/<subject> --readme examples/results/README.md`
