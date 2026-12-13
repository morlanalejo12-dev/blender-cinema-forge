# Submit: reference

Seedance 2.5 reference-to-video, Higgsfield API. Source: https://docs.higgsfield.ai/docs/models/seedance-2-5/reference-to-video

1. Review `look.png` against `start_0001.png` and approve the appearance frame.
2. Put `guide.mp4` and that frame at public URLs and replace the placeholders.
3. Send the request, or run `submit.py --api` with the two URLs.

```bash
curl --request POST \
  --url https://api.higgsfield.ai/bytedance/seedance-2.5/reference-to-video \
  --header "Authorization: Key ${HF_API_KEY_ID}:${HF_API_KEY_SECRET}" \
  --header "Content-Type: application/json" \
  --header "Idempotency-Key: $(uuidgen)" \
  --data '{
  "video_urls": [
    "<public URL of guide.mp4>"
  ],
  "image_urls": [
    "<public URL of the photoreal start frame>"
  ],
  "duration": 5,
  "aspect_ratio": "16:9",
  "resolution": "1080p",
  "generate_audio": false,
  "prompt": "a glass perfume bottle.\nFollow the reference video exactly for the camera path, timing and the placement of every shape; it is a grey layout guide, so take materials, colour and light from the image.\nKeep identical: bottle silhouette, cap, glass finish and lighting from the approved look frame.\nSpeed: slow and steady.\nPreserve the physical proportions of the subject throughout the shot."
}'
```

The answer has `status_url`; poll it until `status` is `completed`, then
`collect.py` saves `video.url` next to the pack.

## plate_lint (packshot)

- start_0001.png: OK
