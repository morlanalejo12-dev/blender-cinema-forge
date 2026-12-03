# Blender blockout → reference images → Seedance 2.5

The method behind the "Blender + Claude → Seedance" reels. The Blender clip is not a finished
animation: it is a motion and camera reference. It fixes what a video model is bad at guessing
(camera path, staging, timing, scale, who is where) and leaves the look, the materials and the
human performance to the model, which gets them from reference images and the prompt.

## 1. The script

What makes the reels work, in order of weight:

- **Scale and a moving camera.** A tiny figure against something huge (a glacier, a city, a
  forest of gates), a camera that travels through the space: aerial descents, low tracking past
  foreground objects, rising reveals. A person standing still next to objects is not a script.
- **A hook in frame 1.** The first frame already moves (a dive, a fast push through foreground).
- **One clear action and a payoff.** Something happens (a collapse, a jump, a reveal) and the last
  seconds pay it off (a wide aerial, a silhouette, a landing).
- **Materials models render well:** water, ice, mist, fire, fabric, skin, weathered wood and
  stone, foliage, crowds at a distance.
- **One continuous move** reads as more cinematic than cuts in 15 s; use cuts only when asked.

Write it as camera beats per second (0–3 s, 3–5 s, …), each with the camera move and the action.

## 2. The blockout prompt

Structure the request for the scene in these blocks (the agent then builds it in Blender):

| Block | Content |
| --- | --- |
| Header | length, aspect, fps, resolution (e.g. 15 s, 16:9, 24 fps, 1280×720) |
| PURPOSE | a reference for an AI video model, not a finished animation; keep it loose and simple: the model copies timing, positions and camera and invents the look and the performance |
| SCENE | the place in primitives: what stands where, how big, what the camera must pass through or under; keep the travel path clear |
| CHARACTER | one simple grey humanoid proxy per character; basic shape and motion only (a walking bob, a paddle stroke); no face, clothing or fingers |
| ACTION | what happens and when; keep it simple; the camera move is the focus |
| CAMERA | one continuous move, smooth paths, eased transitions, an animated look-at target; then the beats per second |
| RULES | camera clear of all geometry; close foreground passes for parallax without clipping; brief occlusions are fine, the subject readable through the tracking sections; no helper objects (grids, axes, path lines, camera gizmos) in the render |
| LOOK | simple preview colours close to the real ones (red gates, grey stone, blue ice, a grey proxy), muted, soft daylight, light mist for depth |
| CHECKS | camera path frame by frame for collisions, sudden turns and roll; a contact sheet at one frame per half second, reviewed and fixed before the full render |
| DELIVER | the MP4, the first frame as PNG (start-image reference), the saved .blend |

Build notes that proved necessary:
- Ease the camera *relative to the subject*: keyframing absolute positions with easing makes the
  camera lag behind a moving subject and lose it between keys.
- Turn the view direction with a slerp between targets, not by moving the look-at point: a target
  that jumps from 4 m to 100 m away whips the camera at the start of the transition.
- Mist: a bounded volume (a large cube) around the action. An Eevee world volume is unbounded and
  renders black. `previz.py` stops if the first frame is black.

Checks: `camcheck.py --subject PREFIX` (collision within 0.4 m, more than 3° of turn per frame,
more than 3° of roll, subject out of frame) must pass; then `previz.py` writes the MP4, the
first-frame PNG and the contact sheet. Read the contact sheet before showing it.

## 3. Reference images

Nano Banana Pro on Higgsfield (up to 14 reference images per generation, output up to 4K; help
center "How to Use Nano Banana on Higgsfield", read 2026-11-30). Usually three images:

- **Character sheet, one per hero.** Several full-body views (front, side, back) and a face
  close-up of ONE person, on a plain neutral grey studio background, soft even light, no text.
  Props the character carries go on the same sheet (a kayak, swords).
- **Scene.** The location at eye level, empty of the cast: scale, materials, light.
- **Aerial or second angle.** The same location from above or from the opposite side. Generate it
  with the scene image as a reference so both show one place.

Give each image a tag (`@Kayaker`, `@GlacierFace`, `@GlacierAerial`) and the blockout clip one too
(`@calving`).

## 4. The Seedance 2.5 prompt

Seedance 2.5 reference-to-video on Higgsfield: video references, image references, 4–30 s,
aspect ratios 16:9, 4:3, 1:1, 3:4, 9:16, 21:9, 480p/720p/1080p, optional audio (docs.higgsfield.ai
"Seedance 2.5 — Reference to video", read 2026-11-30). Prompt structure, one paragraph each:

1. **Task.** Create photorealistic live-action footage of <subject> <place>, using @clip as the
   camera, staging and action reference. Follow its camera path, framing progression, subject
   position, travel path and timing as closely as possible. Preserve its single continuous shot
   with no cuts. Replace the simple Blender figure and surfaces with a realistic person and place.
2. **Character tag.** @Hero defines the person replacing the grey figure: face, hair, wardrobe,
   props. The sheet shows different views and a face close-up of ONE person: use the identity,
   proportions and wardrobe without reproducing the sheet's panels, labels or studio background.
   Show exactly one <person>.
3. **Scene tag.** @Scene defines <materials, details, light>. Preserve them.
4. **Second scene tag.** @Aerial defines the same place from above. Use both images as appearance
   references for one location; adapt them to the layout and perspectives of the video. The video
   decides the geometry, positions, proportions and camera composition.
5. **Action.** What the subject does along the grey figure's route, relative to the environment,
   and when each event happens (in seconds, as in the blockout).
6. **Camera beats.** Restate every move of the reference camera in order, then: match each move's
   timing, viewing direction, camera height, roll and subject size without adding flourishes.
7. **Occlusion and parallax.** Keep the close foreground passes and parallax; obscure the subject
   wherever the reference does, then reveal them. Keep the environment spatially consistent.
8. **Performance.** Use the proxy for travel and timing, but give a natural performance (steps,
   strokes, weight shifts, cloth and hair reacting) instead of the proxy's rigid gliding.
9. **Realism.** What footage this looks like (documentary, drone, camera rig), materials, light,
   natural motion blur, depth from mist.
10. **Sound.** The specific sounds of the scene, in order. No dialogue, music or captions unless
    wanted.

Before every generation: quote the tool, the settings and the credit cost, and wait for the user's
OK. If a tool, tag or setting does not exist in the connector, say so instead of swapping it.

## 5. Review the result

Play the video next to the blockout and check, second by second: cuts and timing, camera path,
subject position, identity against the sheet, anatomy, physics, stray text. Write each difference
with its second and one fix. Change one thing per retry, so you know what worked. Quote the retry
and wait for the OK. If the result is good enough, say so and stop.

## Several characters: colour-ID blockout

When two or more characters or props could be mistaken for each other (a chef and his cooks,
several dishes), paint each one a flat ID colour and say in the prompt which colour is which tag:
`scripts/cast.py cast.json --out plan.json` assigns colours and numbers the references;
`previz.py --plan plan.json` paints them; `breakdown.py` adds the colour key to the social cut.
