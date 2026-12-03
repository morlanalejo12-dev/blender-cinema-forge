# Showcase

Videos made with **blender-cinema-forge**. In each one the skill built the Blender previz (camera,
timing, blocking, a flat colour for every character and prop), and the previz then drove the video
model. Every preview shows the final video on top and the previz below, playing in sync. Click a
preview for the full video with sound.

Pipeline for all four: **Claude Code + blender-cinema-forge** (previz) · **Nano Banana Pro**
(character sheets and location plates) · **Seedance 2.5** omni-reference on **Higgsfield** (video and
native audio, 720p).

## CALVING

<a href="calving/before-after.mp4"><img src="calving/preview.gif" alt="CALVING: final video above, Blender previz below" width="300" align="right"></a>

A lone kayaker paddles toward a 70 m glacier wall. A tower of ice breaks off and the wave it throws
up carries her. She surfs it.

| | |
| --- | --- |
| Format | 15 s · 16:9 · one continuous shot |
| Previz | Drone descent, side tracking, low angle up to the wall, the collapse at 9 s, the wave, the closing aerial |
| References | 3: kayaker sheet, glacier face, glacier from above |
| Generations | 3 images + 1 video (15 s) |
| Higgsfield credits | **111** (3 × 2 + 105) |

[Full video](calving/before-after.mp4) · [Poster](calving/poster.jpg)

<br clear="right">

## ASCENT

<a href="ascent/before-after.mp4"><img src="ascent/preview.gif" alt="ASCENT: final video above, Blender previz below" width="300" align="right"></a>

Dawn on a sea platform. A technician makes the last check, the rocket lifts off, the camera follows
it through the clouds to stage separation, with the curve of the Earth behind.

| | |
| --- | --- |
| Format | 33 s · 16:9 · one continuous shot |
| Previz | Flight over the sea to the tower, the climb along the rocket, ignition, the chase through the clouds. It drives the first 21 s. |
| After 21 s | Stage separation and the ending are a video extension, prompt only, so the physics play out slowly |
| References | 4: technician sheet, rocket sheet, sea platform, view above the clouds |
| Generations | 4 images + 1 video (21 s) + 1 extension (12 s) |
| Higgsfield credits | **239** (4 × 2 + 147 + 84) |

[Full video](ascent/before-after.mp4) · [Poster](ascent/poster.jpg)

<br clear="right">

## RETAKE

<a href="retake/before-after.mp4"><img src="retake/preview.gif" alt="RETAKE: final video above, Blender previz below" width="300" align="right"></a>

One defender against four attackers, with a bomb ticking. A cut-up highlight in a sun-bleached desert
town: sniper, pistol, a flashbang, a shot through a crate and the defuse.

| | |
| --- | --- |
| Format | 30 s · 16:9 · 7 shots with hard cuts |
| Previz | First person, third person and free camera, scope zoom, slow motion, a colour-ID cast (blue, red, yellow, magenta) |
| References | 6: defender, attacker, weapons, bomb, square, long street |
| Generations | 6 images + 1 video (30 s) |
| Higgsfield credits | **222** (6 × 2 + 210) |

[Full video](retake/before-after.mp4) · [Poster](retake/poster.jpg)

<br clear="right">

## FLOODLINE

<a href="floodline/before-after.mp4"><img src="floodline/preview.gif" alt="FLOODLINE: final video above, Blender previz below" width="300" align="right"></a>

A night-storm assault on a hydroelectric dam, cut as an action trailer: helicopters, a sprint along
the crest, the turbine hall, an explosion in slow motion, a gunship and the spillway gates bursting.

| | |
| --- | --- |
| Format | 30 s · 21:9 · 10 shots |
| Previz | Trailer edit with a camera per shot: drone, handheld, bodycam, first person, slow motion |
| References | 6: lead, hostiles, gunship, dam, turbine hall, spillway |
| Generations | 6 images + 1 video (30 s) |
| Higgsfield credits | **222** (6 × 2 + 210) |

[Full video](floodline/before-after.mp4) · [Poster](floodline/poster.jpg)

<br clear="right">

## How the numbers are counted

- Credits are Higgsfield list prices on 1 December 2026: Nano Banana Pro at 2K costs 2 per image,
  Seedance 2.5 at 720p with audio costs 7 per second. Prices change.
- Only the generations in the final video count. Variants made to compare and then dropped are not
  included.
- The previz costs no credits: it renders locally in Blender.

## Add a project

Each project is a folder with three files:

```text
showcase/<name>/
  before-after.mp4   final video on top, previz below, 720x1280, under 10 MB
  preview.gif        5-second loop of the best moment, 360 px wide
  poster.jpg         one still, 720 px wide
```

Then add a section above with the same table (format, previz, references, generations, credits), and
a row in the Showcase table of the main [README](../README.md).

---

<sub>Blender, Claude and Higgsfield names and logos in these videos are trademarks of their owners,
used only to say which tools each video was made with.</sub>
