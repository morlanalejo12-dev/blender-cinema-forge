#!/usr/bin/env python3
"""Bring a generated video next to its pack and build its row for examples/results/README.md.

python3 collect.py examples/results/bottle --job pack/job.json --as with-pack [--wait]
python3 collect.py examples/results/bottle --file ~/Downloads/clip.mp4 --as control
python3 collect.py examples/results/bottle --readme examples/results/README.md

A result folder holds pack/, control.png, with-pack.mp4, control.mp4 and notes.md. --job
polls the status_url that submit.py --api saved (HF_API_KEY_ID / HF_API_KEY_SECRET) and
downloads video.url; --file copies a clip you downloaded from a web app. Every clip present
gets a contact sheet (<name>_contact.jpg, 4 frames) that stays in Git; the .mp4 does not.
The row comes from notes.md ("key: value" lines: model, preset, date, credits, verdict);
with --readme it replaces the row whose first cell is the folder name.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

CLIPS = ("with-pack", "control")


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


def fetch_job(job_path, dest, wait):
    job = json.load(open(job_path, encoding="utf-8"))
    auth = f"Key {os.environ.get('HF_API_KEY_ID', '')}:{os.environ.get('HF_API_KEY_SECRET', '')}"
    deadline = time.time() + 30 * 60
    while True:
        req = urllib.request.Request(job["status_url"], headers={"Authorization": auth})
        with urllib.request.urlopen(req, timeout=60) as r:
            status = json.load(r)
        if status.get("status") == "completed":
            break
        # only "queued" and "completed" are documented: anything else is printed, not guessed
        print(f"{job.get('request_id')}: {status.get('status')}", flush=True)
        if not wait or time.time() > deadline:
            sys.exit("not completed yet: run again later, or with --wait")
        time.sleep(15)
    job["result"] = status
    json.dump(job, open(job_path, "w", encoding="utf-8"), indent=2)
    urllib.request.urlretrieve(status["video"]["url"], dest)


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
