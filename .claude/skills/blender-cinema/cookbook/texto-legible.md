# Readable on-screen text

## Goal

3D text or a title that reads on a phone, in a compressed H.264 and in the first 12 frames. For
image-to-video, text is the first thing a model warps: name it in "keep identical".

## Minimal shotlist

| id | frames | lens | move | what |
| --- | --- | --- | --- | --- |
| S010 | 72 | 50 | push_in | The title comes into focus |
| S020 | 48 | 35 | static | The title held, no motion |

## Preset

Look `clean_commercial`; front camera, no orbit.

## Key settings

- Minimum text height: 5% of the frame height (54 px at 1080p).
- Hold the text at least 1.5 s + 0.3 s per word before cutting.
- Contrast: luminance difference ≥ 40% against the background; if not, a shadow or a box.
- Extrusion 2–5% of the letter height and a small bevel: the edge catches light.
- Motion blur off on text that moves fast toward the camera.
- Safe margin: 5% on each side (title safe).

## Typical mistakes

- Depth of field leaving the text soft on the reading frame.
- Pure white text over a bright sky: it disappears in AgX.
- A thin font at 720p: strokes vanish in compression.

## Definition of done

It reads on the contact sheet at 480 px wide and in the MP4 at 50% zoom.
