# Three A/B cases for Higgsfield and Kling

These cases apply [the A/B protocol](PROTOCOL.md) to three camera moves. Each compares the provider's
own camera tool with the camera move baked by Forge, on the same start image.

**Status: no generation has been made.** Every provider result below is pending. What is marked
"verified here" was run locally in Blender, with no provider involved. Each generation spends the
owner's credits and uploads the plates (and, in the native arm, the reference image) to the provider.
Run them only with the owner's OK.

## What is recorded, and how

One row per attempt in `trials.csv`, failed attempts included, using the columns of `ab.py`
(`examples/ab/trials.test.csv` shows the format). Four results are kept apart, never folded into one
score:

| Result | Column | How it is measured |
| --- | --- | --- |
| Camera fidelity | `camera`: pass, deviates, indeterminate | `compare.py --plan packs/<case> --video clip.mp4 --out report`, overall verdict. An indeterminate verdict stays indeterminate until a person marks the subject (`--annotations`). |
| Deformation | `deformation`: none, minor, blocking | the evaluator, blind, against the case's list of observable failures |
| Attempts | one row each | until the first approval or the retry limit |
| Cost | `cost_usd`, `prep_min`, `review_min` | the provider's charge for that attempt, and minutes of work |

Approval (`approved`) stays the protocol's five-yes rubric. A clip can keep the camera and still
deform, or the other way round: that is why the two are separate columns.

```bash
python3 .claude/skills/blender-cinema/scripts/ab.py report trials.csv --scores blind/scores.csv --key blind-key.csv --minute-usd 0.5
```

`compare.py` measures where the subject sits on screen. A displacement on screen does not prove which
3D path the camera took, so camera fidelity is also one of the rubric questions.

## Rules shared by the three cases

- **The variable**: how the camera move reaches the model, nothing else. `native`: the start image
  plus the provider's own camera tool (a Higgsfield preset, Kling's `camera_control`, or words in the
  prompt where no control exists). `forge`: the same start image plus the pack's end plate, so the
  start/end pair carries the move, with the hold preset where the provider has one and `prompt.txt`.
- **Fixed in both arms**: the start image (the pack's `start_0001.png`, so subject, light and look are
  identical), the brief text below, model and version, mode (Kling pro for start + end frame),
  length, resolution, aspect 16:9, seed policy, up to 4 attempts, stop at the first approval, the
  same maximum spend per case. A coin decides which arm goes first.
- **Not tested here**: whether a Forge plate looks better than the provider's own image. That is a
  different trial, with the look as its variable.
- **Rights**: the jar, the corridor and the lighthouse are built in this repository. A client's asset
  goes to a provider only with the client's OK.

## 1. Jar orbit (Kling)

Brief: "A slow orbit around a jar of marmalade on a plinth; the label FORGE stays readable to the end."

| | |
| --- | --- |
| Native arm | `start_0001.png` of option A as the image and a prompt asking for a slow counter-clockwise orbit of about 20°. Kling's public `camera_control` has no orbit axis, so the words carry the move. |
| Forge arm | The pack of option A: `start_0001.png` as the image, `end_0240.png` as `image_tail`, `prompt.txt`. |
| Fixed | the start image, Kling model and version, pro mode, 10 s, 1080p. |
| Observable failures | the jar spins and the background stays still (a product turn, not an orbit); the camera goes clockwise; the end frame shows the label further round than option A's end plate; letters of FORGE change, blur into other letters or disappear while still facing the camera; the glass, lid or label change shape or size; the jar slides on its plinth. |

Verified here (Blender, no provider), with the commands in [the jar example](../jar/README.md): two
options of the same start, lens (35 mm), length (240 frames) and light; A 21° keeps 85% of the
printed mark facing the camera at the end, B 46° keeps 57%; `--choose A` packs A's camera, checked
frame by frame. Provider results: **pending**.

## 2. Corridor advance (Higgsfield)

Brief: "The camera moves forward down a long corridor of wall panels, at a steady pace, toward a white
crate at the far end."

| | |
| --- | --- |
| Native arm | `start_0001.png` with Higgsfield's verified preset `Dolly In`. |
| Forge arm | `start_0001.png` and `end_0120.png` as start and end frames, preset `Static` (named in `preset.txt`: the pair already carries the move), `prompt.txt`. |
| Fixed | the start image, Higgsfield model and version, 5 s, 1080p. |
| Observable failures | the camera drifts sideways or turns, so the vanishing point leaves the centre; walls or pillars bend or breathe; pillars appear, vanish or change count; the ceiling light strip flickers or breaks; the crate changes size faster than the walls (a zoom, not a move); the camera stops or speeds up mid-shot; it ends nearer or further than `end_0120.png`. |

```bash
python3 .claude/skills/blender-cinema/scripts/forge.py --subject "a long corridor of wall panels with a white crate at the far end" --purpose interior --move dolly_in --model higgsfield --carry pair --seconds 5 --out packs/corridor
```

Verified here (Blender, no provider): the pack builds in about a minute on a 4-core CPU, with a 24 mm
start plate and end plate 120 frames apart, both passing `plate_lint`, and `preset.txt` set to
`Static`. Provider results: **pending**.

## 3. Ascent beside a lighthouse (Kling)

Brief: "The camera rises beside a white lighthouse tower on a headland and ends looking down on its
roof, the tower always in frame."

| | |
| --- | --- |
| Native arm | `start_0001.png` with `camera_control` simple, `vertical` +5 (the documented axis and a starting strength, `presets/models.json`). |
| Forge arm | `start_0001.png` and `end_0120.png` as `image_tail`, no `camera_control`: never two moves. |
| Fixed | the start image, Kling model and version, pro mode, 5 s, 1080p. |
| Observable failures | the camera only tilts, so the hills and the tower keep their overlap (no parallax) instead of the camera rising; the tower leans, bends or stretches; the roof changes shape or colour; the horizon rolls; the rise stops short of the end plate's view down on the roof; the sky or the shadows flicker. |

```bash
python3 .claude/skills/blender-cinema/scripts/forge.py --subject "a white lighthouse on a grassy headland" --purpose establishing --move crane_up --model kling --seconds 5 --out packs/lighthouse
```

Verified here (Blender, no provider): the pack builds in about 35 s; the baked crane rises from eye
level to a view down on the roof over 120 frames, both plates pass `plate_lint`, and `kling.json`
names `end_0120.png` in `image_tail`. The built-in tower is a blockout (white cylinder, dark roof,
no lamp): a client's model goes in with `--subject-file`. Provider results: **pending**.

## Results

| Case | Arm | Attempts | Camera fidelity | Deformation | Approved | Cost (USD) | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Jar orbit | native | pending | pending | pending | pending | pending | no generation yet |
| Jar orbit | forge | pending | pending | pending | pending | pending | no generation yet |
| Corridor advance | native | pending | pending | pending | pending | pending | no generation yet |
| Corridor advance | forge | pending | pending | pending | pending | pending | no generation yet |
| Lighthouse ascent | native | pending | pending | pending | pending | pending | no generation yet |
| Lighthouse ascent | forge | pending | pending | pending | pending | pending | no generation yet |

Fill this table from `ab.py report` once real attempts exist, with `data` set to `real` in every row.
Three cases are too few to say that one arm is cheaper; they say where each arm fails.
