# Pack pack for reference

Plate target `plate`, 16:9, 1280x720, 50.0 mm. Move `orbit`, carried by the reference clip; margin required: low.

- `start_0001.png`: start keyframe
- `mask_0001.png`: subject mask, white on black
- `prompt.txt`: paste as the prompt
- `negative.txt`: negative prompt, if the model takes one
- `still.json`: frame, camera and lens of the render
- `guide.mp4`: upload as the reference video (5.0 s, 24 fps)
- Start keyframe: composition guide. Upload the approved photoreal frame as the look reference.
- `depth.mp4`: optional depth conditioning
- `mask.mp4`: optional subject mask conditioning
- `camera.json`: per-frame camera (Blender and OpenCV) for camera-conditioned models

Two steps, the same route as "animate in Blender, make it real with AI":
1. Review `look.png` against the start plate and approve the appearance frame.
2. Seedance 2.5 reference-to-video (Higgsfield): `seedance.json` holds the request; the guide clip is the motion reference, the photoreal frame the look reference.

## plate_lint (profile packshot)

- start_0001.png: OK
