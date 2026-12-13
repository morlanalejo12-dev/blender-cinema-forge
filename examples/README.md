# Visual reference catalog

Choose the camera decision you need to communicate. Open a compact pack for a single move or a blockout for timed action.

## Single camera moves

| Shot and plate | What the model should preserve | Source and upload |
| --- | --- | --- |
| ![Corridor](results/corridor/plate.jpg) **Dolly down a corridor** | Straight verticals, pillar spacing and a stable vanishing point as the cube approaches. | [Blender scene](results/corridor/pack/scene.blend) · [Start PNG](results/corridor/pack/start_0001.png) and the Dolly In preset · [Prompt and settings](results/corridor/pack/submit.md) |
| ![Lighthouse](results/lighthouse/plate.jpg) **Crane past a lighthouse** | Direction of ascent, tower silhouette and coastline at the end of the shot. | [Animated scene](results/lighthouse/pack/scene_move.blend) · [Start PNG](results/lighthouse/pack/start_0001.png) and [end PNG](results/lighthouse/pack/end_0120.png) · [Kling settings](results/lighthouse/pack/submit.md) |
| ![Bottle proxy](results/bottle/plate.jpg) **Orbit a product** | The proxy fixes framing and camera distance. The approved look frame supplies the bottle design and finish. | [Animated scene](results/bottle/pack/scene_move.blend) · [Motion guide](results/bottle/pack/guide.mp4) · [Appearance frame for review](results/bottle/pack/look.png) · After approval, upload both using the [request](results/bottle/pack/submit.md). |

## Timed action and edits

The posters pair the final image above its blockout. The comparison movies are for review. For generation, render the camera-only or staged previz from the scene and supply the character, prop and location images listed in the [project breakdowns](../showcase/README.md).

| Example | Decision to study | Source and result |
| --- | --- | --- |
| ![Calving](../showcase/calving/poster.jpg) **CALVING** | Keep a moving kayak readable against a glacier. Time the collapse at second nine. | [Blockout](blockouts/calving.py) · [Timed beats, image prompts and input filenames](blockouts/calving.json) · [Comparison](../showcase/calving/before-after.mp4) |
| ![Ascent](../showcase/ascent/poster.jpg) **ASCENT** | Hand off camera attention from platform to rocket. The first 21 seconds use the previz, followed by a 12-second extension. | [Blockout and camera beats](blockouts/ascent.py) · [Comparison](../showcase/ascent/before-after.mp4) |
| ![Retake](../showcase/retake/poster.jpg) **RETAKE** | Track character identity across seven cuts and changing viewpoints. | [Blockout and cast IDs](blockouts/retake.py) · [Comparison](../showcase/retake/before-after.mp4) |
| ![Floodline](../showcase/floodline/poster.jpg) **FLOODLINE** | Stage wide and close views across ten cuts in 21:9. | [Blockout](blockouts/floodline.py) · [Shot plan and input filenames](blockouts/floodline.json) · [Comparison](../showcase/floodline/before-after.mp4) |

## Before submitting

Compare the upload image with the brief at the intended aspect ratio. Check the silhouette, the positions of foreground and background, each named object and any visible branding. For an approach or retreat, allow the subject's apparent size to follow perspective. Record whether each input supplies composition, appearance or movement. The [plate checks](../.claude/skills/blender-cinema/scripts/plate_lint.py) measure image properties. Art direction needs a visual check against the brief.
