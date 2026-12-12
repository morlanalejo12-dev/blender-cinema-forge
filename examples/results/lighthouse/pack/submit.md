# Submit: kling

Kling image-to-video. These field names come from the ComfyUI and AI SDK docs
(see presets/models.json); no official endpoint was verified, so there is no curl.

- image: `start_0001.png`
- image_tail: `end_0120.png` (pro mode)
- prompt and negative_prompt: below

```text
a lighthouse on a sea cliff at sunset.
The camera move is already in the keyframes; add no camera motion.
Keep identical: tower proportions, roof silhouette, coastline and sunset lighting.
Speed: slow and steady.
Preserve the physical proportions of the subject throughout the shot.
```

```text
morphing, subject changes shape, warping at the frame edges, flicker, camera drift, extra objects, melting, jitter
```

## plate_lint (plate)

- start_0001.png: OK
  - margin for crane_up: not measurable (background is not dark); check the 8% margin by eye
- end_0120.png: OK
  - margin for crane_up: not measurable (background is not dark); check the 8% margin by eye
