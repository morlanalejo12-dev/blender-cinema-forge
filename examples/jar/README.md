# Jar orbit: two camera options before the pack

The request: "Hacé una órbita lenta alrededor de este frasco para Kling. La etiqueta tiene que seguir
visible." ("A slow orbit around this jar for Kling. The label must stay visible.")

`jar.glb` is a glass jar of marmalade with a paper label on one side. The label faces +X, away from
Forge's default camera at -Y, so Forge has to find the front before it can keep it in view. The
materials `Label` (the paper) and `Label Ink` (the printed FORGE) mark it. `make_jar.py` rebuilds
the file byte for byte, and its `--no-label` and `--marker` flags build the variants without a known
front and with a `FRONT` empty.

## Reproduce

From the repository root, with Blender 4.2+ and ffmpeg (`python3 .claude/skills/blender-cinema/scripts/doctor.py`):

```bash
python3 .claude/skills/blender-cinema/scripts/forge.py --subject "a jar of marmalade" --subject-file examples/jar/jar.glb --move orbit --model kling --seconds 10 --lens 35 --keep-visible label --options --out packs/jar
```

About 20 s with Cycles on a 4-core 2.1 GHz CPU, no GPU. It prints:

```text
options: <repo>/packs/jar/options/sheet.jpg (start | middle | end, one row each)
   A · orbit 21° counter-clockwise seen from above (the camera travels to its right) · label kept: the printed mark keeps 85% or more of its frame-1 facing area at every sampled frame, 85% at the end
   B · orbit 46° counter-clockwise seen from above (the camera travels to its right) · label turns away: the printed mark keeps 57% of its frame-1 facing area at frame 240 (minimum 75%)
   same start, lens 35 mm, 240 frames (10 s), light and subject: checked
next: python3 .claude/skills/blender-cinema/scripts/forge.py --out packs/jar --choose A|B
```

The sheet below is that run's `options/sheet.jpg`; a rerun gives the same file, byte for byte.

![Two orbits of the same jar: A keeps FORGE facing the camera, B ends with the F turned away](sheet.jpg)

Then pack the option you choose. Only that option gets plates and a mask:

```bash
python3 .claude/skills/blender-cinema/scripts/forge.py --out packs/jar --choose A
```

About 40 s on the same CPU. The pack's camera is option A's, checked frame by frame (path `6cc85776aa84` on the
run above), and `README.md` in the pack says which file to upload where:

![Pack of option A: start plate, end plate and subject mask](pack-a.jpg)

`--choose` with no letter continues the saved choice; `--choose B` replaces the pack and keeps
option A's files in `.bcf-previous`. Nothing is previewed again.

## Why one arc or the other

Both options start on the same frame, at the same lens, length, light and subject; only the arc
changes. Both stay under the slow-orbit limit for 35 mm and 10 s (51.8°, from the HFOV/7 per second
judder rule), so neither judders.

- **A, 21°**: the printed mark keeps 85% of its frame-1 area facing the camera at the end. FORGE stays
  whole on the sheet. Choose it when the label is the point of the shot.
- **B, 46°**: twice the parallax and a stronger sense of the jar's volume, but at the end the mark is
  46° off the camera and keeps 57% of its facing area: on the sheet the F has turned away. Choose it
  when the shape matters more than reading the label at the last frame.

The percentages measure geometry: how much of the printed mark faces the camera within 60° and is
not hidden by anything else. They do not read the text. Whether the label is legible is judged on
the sheet and the plates, by eye.

Without `--lens` the packshot lens is 50 mm: the limit drops to 36.3° and the options become 15° and
33° (94% and 74% at the end, B just under the 75% minimum).

## What a generated video should show

The pack fixes the start and end frames; what Kling does between them is not checked here. No
video has been generated for this example yet: the results in [the A/B cases](../ab/cases.md) are
pending.
