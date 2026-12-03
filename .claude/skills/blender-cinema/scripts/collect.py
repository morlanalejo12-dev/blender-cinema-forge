#!/usr/bin/env python3
"""Bring a generated video next to its pack and build its row for examples/results/README.md.

python3 collect.py examples/results/bottle --job pack/job.json --as with-pack [--wait]
python3 collect.py examples/results/bottle --file ~/Downloads/clip.mp4 --as control
python3 collect.py examples/results/bottle --readme examples/results/README.md

A result folder holds pack/, control.png, with-pack.mp4, control.mp4 and notes.md. --job
polls the Higgsfield API for the request_id that submit.py --api saved (HF_API_KEY_ID /
HF_API_KEY_SECRET go only to that host) and downloads video.url; --file copies a clip you downloaded from a web app. Every clip present
gets a contact sheet (<name>_contact.jpg, 4 frames) that stays in Git; the .mp4 does not.
The row comes from notes.md ("key: value" lines: model, preset, date, credits, verdict);
with --readme it replaces the row whose first cell is the folder name.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

CLIPS = ("with-pack", "control")
# The only host that gets the key. docs.higgsfield.ai: GET /requests/REQUEST_ID/status
API = "https://api.higgsfield.ai"
MAX_STATUS = 1024**2
MAX_VIDEO = 1024**3


def notes(folder):
    out = {}
    path = os.path.join(folder, "notes.md")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            k, sep, v = line.partition(":")
            if sep and k.strip().lower() in ("model", "preset", "date", "credits", "verdict"):
                out[k.strip().lower()] = v.strip()
    return out


def row(folder):
    n, name = notes(folder), os.path.basename(os.path.normpath(folder))
    cells = [name, n.get("model", "TODO(human)"), n.get("credits", "TODO(human)")]
    for clip in CLIPS:
        jpg = f"{name}/{clip}_contact.jpg"
        cells.append(
            f"![{clip}]({jpg})"
            if os.path.exists(os.path.join(folder, f"{clip}_contact.jpg"))
            else "TODO(human)"
        )
    cells.append(n.get("verdict", "TODO(human)"))
    return "| " + " | ".join(cells) + " |"


def replace_row(readme, new):
    lines = open(readme, encoding="utf-8").read().splitlines()
    first = new.split("|")[1]
    hits = [
        i for i, line in enumerate(lines) if line.startswith("|") and line.split("|")[1] == first
    ]
    if not hits:
        sys.exit(f"no row starting with |{first}| in {readme}")
    lines[hits[0]] = new
    open(readme, "w", encoding="utf-8").write("\n".join(lines) + "\n")


def origin(url):
    return urllib.parse.urlsplit(url)[:2]


class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    """urllib forwards Authorization on redirects, so leaving the host is refused.

    A POST follows none: urllib would turn it into a GET.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req.data is not None:
            sys.exit("refused a redirect of the request: nothing saved")
        if origin(newurl) != origin(req.full_url):
            sys.exit(f"refused a redirect to another host: {origin(newurl)[1]}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get(url, out, limit, headers=None, data=None):
    """Copy the body of url to the file object out, up to limit bytes. data makes it a POST."""
    opener = urllib.request.build_opener(SameHostRedirect)
    with opener.open(
        urllib.request.Request(url, headers=headers or {}, data=data), timeout=60
    ) as r:
        size, declared = 0, r.headers.get("Content-Length")
        while chunk := r.read(64 * 1024):
            size += len(chunk)
            if size > limit:
                sys.exit(f"the answer is larger than {limit} bytes: nothing saved")
            out.write(chunk)
    if declared is not None and size != int(declared):
        sys.exit(f"incomplete download ({size} of {declared} bytes): run it again")


@contextlib.contextmanager
def atomic(path):
    """Write next to path and rename at the end, so a failure leaves the old file alone."""
    tmp = path + ".part"
    try:
        with open(tmp, "wb") as f:
            yield f
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def valid_id(request_id):
    return isinstance(request_id, str) and re.fullmatch(r"[A-Za-z0-9_-]+", request_id)


def fetch_job(job_path, dest, wait):
    with open(job_path, encoding="utf-8") as f:
        job = json.load(f)
    # job.json travels with the pack: none of its URLs decides where the key goes
    if origin(job.get("endpoint", API)) != origin(API):
        sys.exit(f"{job_path} is from another provider: only {API} is supported")
    request_id = job.get("request_id")
    if not valid_id(request_id):
        sys.exit(f"{job_path} has no valid request_id")
    key_id, secret = os.environ.get("HF_API_KEY_ID"), os.environ.get("HF_API_KEY_SECRET")
    if not (key_id and secret):
        sys.exit("--job needs HF_API_KEY_ID and HF_API_KEY_SECRET in the environment")
    auth = {"Authorization": f"Key {key_id}:{secret}"}
    deadline = time.time() + 30 * 60
    while True:
        answer = io.BytesIO()
        get(f"{API}/requests/{request_id}/status", answer, MAX_STATUS, auth)
        status = json.loads(answer.getvalue())
        if status.get("status") == "completed":
            break
        # only "queued" and "completed" are documented: anything else is printed, not guessed
        print(f"{request_id}: {status.get('status')}", flush=True)
        if not wait or time.time() > deadline:
            sys.exit("not completed yet: run again later, or with --wait")
        time.sleep(15)
    url = (status.get("video") or {}).get("url") or ""
    if origin(url) != origin(API) and origin(url)[0] != "https":
        sys.exit("the video URL is not https: nothing downloaded")
    with atomic(dest) as f:
        get(url, f, MAX_VIDEO)
    job.pop("result", None)  # older versions stored the whole answer here
    job["status"] = "completed"
    with atomic(job_path) as f:
        f.write(json.dumps(job, indent=2).encode())


def contact(clip, jpg):
    dur = float(
        subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", clip],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", clip, "-vf",
         f"fps=4/{max(dur, 0.1):.3f},scale=480:-2,tile=4x1", "-frames:v", "1", jpg],
        check=True,
    )  # fmt: skip


def main():
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog=__doc__.split("\n", 2)[2],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("folder", help="a result folder: examples/results/<subject>")
    ap.add_argument("--as", dest="name", choices=CLIPS, help="which clip --job or --file is")
    ap.add_argument("--job", help="job.json from submit.py --api (relative to the folder)")
    ap.add_argument("--file", help="a clip you downloaded yourself")
    ap.add_argument("--wait", action="store_true", help="poll until the job is done")
    ap.add_argument("--readme", help="replace this subject's row in the results README")
    a = ap.parse_args()

    if (a.job or a.file) and not a.name:
        sys.exit("--job and --file need --as with-pack or --as control")
    if a.name:
        dest = os.path.join(a.folder, f"{a.name}.mp4")
        if a.job:
            fetch_job(os.path.join(a.folder, a.job), dest, a.wait)
        elif a.file:
            shutil.copyfile(a.file, dest)
    for clip in CLIPS:
        mp4 = os.path.join(a.folder, f"{clip}.mp4")
        if os.path.exists(mp4):
            contact(mp4, os.path.join(a.folder, f"{clip}_contact.jpg"))
    line = row(a.folder)
    if a.readme:
        replace_row(a.readme, line)
    print(line)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import clierr

    clierr.run(main, __file__)
