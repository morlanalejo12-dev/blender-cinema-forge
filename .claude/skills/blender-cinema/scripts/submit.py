#!/usr/bin/env python3
"""Turn a pack into the exact request for its model, and optionally send it.

python3 submit.py packs/S010                       lint the plates, write packs/S010/submit.md
python3 submit.py packs/S010 --print-curl --video-url URL --image-url URL
python3 submit.py packs/S010 --api --video-url URL --image-url URL

Only requests that are publicly documented are written as calls:
  reference   Seedance 2.5 reference-to-video on the Higgsfield API (docs.higgsfield.ai,
              read 2026-11-30). --api needs HF_API_KEY_ID and HF_API_KEY_SECRET in the
              environment and public URLs for guide.mp4 and the photoreal first frame: the
              docs show no upload endpoint, so host the files yourself. The
              request_id goes to job.json; collect.py fetches the video.
  higgsfield  Camera Controls presets are picked in the web app: steps, no call.
  kling       the fields of kling.json; no official endpoint was verified, so no curl.
  generic     upload steps.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import collect  # noqa: E402
import pack_shot  # noqa: E402

API = "https://api.higgsfield.ai/bytedance/seedance-2.5/reference-to-video"
DOCS = "https://docs.higgsfield.ai/docs/models/seedance-2-5/reference-to-video"


def model_of(pack):
    for name, model in (("seedance.json", "reference"), ("kling.json", "kling")):
        if os.path.exists(os.path.join(pack, name)):
            return model
    return "higgsfield" if os.path.exists(os.path.join(pack, "preset.txt")) else "generic"


def read(pack, name):
    path = os.path.join(pack, name)
    return open(path, encoding="utf-8").read().strip() if os.path.exists(path) else ""


def seedance_body(pack, video_url=None, image_url=None):
    body = {
        k: v
        for k, v in json.load(open(os.path.join(pack, "seedance.json"), encoding="utf-8")).items()
        if not k.startswith("_")
    }
    body["prompt"] = read(pack, "prompt.txt")
    if video_url:
        body["video_urls"] = [video_url]
    if image_url:
        body["image_urls"] = [image_url]
    return body


def curl(body):
    data = json.dumps(body, indent=2).replace("'", "'\\''")
    return (
        f"curl --request POST \\\n  --url {API} \\\n"
        '  --header "Authorization: Key ${HF_API_KEY_ID}:${HF_API_KEY_SECRET}" \\\n'
        '  --header "Content-Type: application/json" \\\n'
        '  --header "Idempotency-Key: $(uuidgen)" \\\n'
        f"  --data '{data}'"
    )


def plates(pack):
    meta = json.load(open(os.path.join(pack, "still.json"), encoding="utf-8"))
    files = [f for r, f in meta["files"].items() if f.endswith(".png") and r != "mask"]
    return meta, [os.path.join(pack, f) for f in files]


def instructions(pack, model, meta, video_url=None, image_url=None):
    start = meta["files"].get("start", "the start plate")
    prompt, negative = read(pack, "prompt.txt"), read(pack, "negative.txt")
    if model == "reference":
        body = seedance_body(pack, video_url, image_url)
        look = (
            f"Review `look.png` against `{start}` and approve the appearance frame."
            if os.path.isfile(os.path.join(pack, "look.png"))
            else f"Make a photoreal version of `{start}` that keeps its framing exactly."
        )
        return [
            "Seedance 2.5 reference-to-video, Higgsfield API. Source: " + DOCS,
            "",
            f"1. {look}",
            "2. Put `guide.mp4` and that frame at public URLs and replace the placeholders.",
            "3. Send the request, or run `submit.py --api` with the two URLs.",
            "",
            "```bash",
            curl(body),
            "```",
            "",
            "The answer has `status_url`; poll it until `status` is `completed`, then",
            "`collect.py` saves `video.url` next to the pack.",
        ]
    if model == "higgsfield":
        end = meta["files"].get("end")
        upload = f"Upload `{start}` as the image."
        if end:
            upload = f"Use a start/end workflow. Upload `{start}` first and `{end}` last."
        preset = read(pack, "preset.txt")
        select = "Leave the preset empty." if preset == "none" else f"Pick the preset `{preset}`."
        return [
            "Higgsfield web app, Camera Controls. The presets have no documented API call.",
            "",
            f"1. {upload}",
            f"2. {select}",
            "3. Paste the prompt below. Leave everything else at its default.",
            "",
            "```text",
            prompt,
            "```",
        ]
    if model == "kling":
        fields = {
            k: v
            for k, v in json.load(open(os.path.join(pack, "kling.json"), encoding="utf-8")).items()
            if not k.startswith("_") and k != "image_tail"
        }
        end = meta["files"].get("end")
        return [
            "Kling image-to-video. These field names come from the ComfyUI and AI SDK docs",
            "(see presets/models.json); no official endpoint was verified, so there is no curl.",
            "",
            f"- image: `{start}`" + (f"\n- image_tail: `{end}` (pro mode)" if end else ""),
            "- prompt and negative_prompt: below",
            *(["- other fields: " + json.dumps(fields)] if fields else []),
            "",
            "```text",
            prompt,
            "```",
            "",
            "```text",
            negative,
            "```",
        ]
    return [
        f"Any image-to-video model: upload `{start}`"
        + (f" and `{meta['files']['end']}` as the last frame" if "end" in meta["files"] else "")
        + ", paste the prompt, and the negative prompt if the model takes one.",
        "",
        "```text",
        prompt,
        "```",
    ]


def send(pack, body):
    key_id, secret = os.environ.get("HF_API_KEY_ID"), os.environ.get("HF_API_KEY_SECRET")
    if not (key_id and secret):
        sys.exit("--api needs HF_API_KEY_ID and HF_API_KEY_SECRET in the environment")
    if any(u.startswith("<") for u in body["video_urls"] + body["image_urls"]):
        sys.exit("--api needs --video-url and --image-url: public URLs of guide.mp4 and the frame")
    idem = str(uuid.uuid4())
    answer = io.BytesIO()
    collect.get(
        API,
        answer,
        collect.MAX_STATUS,
        {
            "Authorization": f"Key {key_id}:{secret}",
            "Content-Type": "application/json",
            "Idempotency-Key": idem,
        },
        json.dumps(body).encode(),
    )
    try:
        request_id = json.loads(answer.getvalue())["request_id"]
    except (ValueError, KeyError, TypeError):
        request_id = None
    if not collect.valid_id(request_id):
        sys.exit(f"the answer has no valid request_id; it may be queued: idempotency key {idem}")
    job = {"request_id": request_id, "idempotency_key": idem, "endpoint": API}
    with collect.atomic(os.path.join(pack, "job.json")) as f:
        f.write(json.dumps(job, indent=2).encode())
    return job


def main():
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog=__doc__.split("\n", 2)[2],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("pack", help="a pack folder written by forge.py or pack_shot.py")
    ap.add_argument("--video-url", help="public URL of guide.mp4 (reference packs)")
    ap.add_argument("--image-url", help="public URL of the photoreal first frame (reference)")
    ap.add_argument("--profile", choices=["plate", "clay", "packshot"], default="plate")
    ap.add_argument("--print-curl", action="store_true", help="print the call and stop")
    ap.add_argument("--api", action="store_true", help="send it (reference packs only)")
    ap.add_argument("--force", action="store_true", help="write submit.md even if lint fails")
    a = ap.parse_args()

    model = model_of(a.pack)
    if (a.api or a.print_curl) and model != "reference":
        sys.exit(f"this is a {model} pack: only reference packs have a documented API call")
    if a.print_curl:
        print(curl(seedance_body(a.pack, a.video_url, a.image_url)))
        return

    meta, files = plates(a.pack)
    move = (meta.get("move") or {}).get("move", "static")
    key, _ = pack_shot.resolve(move)
    lint_lines, failed = pack_shot.lint_all(files, key, a.profile)
    if failed and not a.force:
        print("\n".join(lint_lines))
        sys.exit("plate_lint failed: nothing to submit (fix the plate or pass --force)")

    text = "\n".join(
        [f"# Submit: {model}", ""]
        + instructions(a.pack, model, meta, a.video_url, a.image_url)
        + ["", f"## plate_lint ({a.profile})", ""]
        + lint_lines
    )
    with open(os.path.join(a.pack, "submit.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(f"wrote {os.path.join(a.pack, 'submit.md')}")

    if a.api:
        job = send(a.pack, seedance_body(a.pack, a.video_url, a.image_url))
        print(f"queued {job.get('request_id')}: job.json; run collect.py to fetch the video")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
