# Pack pack for kling

Plate target `plate`, 16:9, 1280x720, 50.0 mm. Move `crane_up`, carried by the start/end pair; margin required: high above.

- `start_0001.png`: start keyframe
- `end_0120.png`: end keyframe
- `mask_0001.png`: subject mask, white on black
- `prompt.txt`: paste as the prompt
- `negative.txt`: negative prompt, if the model takes one
- `still.json`: frame, camera and lens of the render
- `kling.json`: request fields from the public docs; set them in your client or API call
  - start + end frame needs pro mode (ai-sdk.dev/providers/ai-sdk-providers/klingai)

## plate_lint (profile plate)

- start_0001.png: OK
  - margin for crane_up: not measurable (background is not dark); check the 8% margin by eye
- end_0120.png: OK
  - margin for crane_up: not measurable (background is not dark); check the 8% margin by eye
