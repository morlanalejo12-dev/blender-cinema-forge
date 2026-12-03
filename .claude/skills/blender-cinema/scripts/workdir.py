"""Safe output folders: one run at a time, staged writes, the previous valid pack kept.

A run builds in a hidden folder next to the destination and only moves files in when every
step passed. Files of the earlier pack go to .bcf-previous (one generation). A file the
operator edited, or one Forge did not write, is never overwritten: it is renamed.
"""

from __future__ import annotations

import contextlib
import fnmatch
import json
import os
import shutil
import sys
import tempfile

import manifest

PREVIOUS = ".bcf-previous"
LOCK = ".forge.lock"
# what packs made before the manifest contain
LEGACY = (
    "start_*.png", "end_*.png", "start_*.exr", "end_*.exr", "mask_*.png", "guide.mp4",
    "depth.mp4", "mask.mp4", "camera.json", "guide.json", "still.json", "brief.json",
    "prompt.txt", "negative.txt", "preset.txt", "kling.json", "seedance.json", "README.md", "preview.jpg",
    "scene.blend", "scene_move.blend",
)  # fmt: skip


@contextlib.contextmanager
def lock(folder):
    """Exclusive lock on the folder; a second run is rejected. The OS frees it if we die."""
    os.makedirs(folder, exist_ok=True)
    f = open(os.path.join(folder, LOCK), "a+")  # noqa: SIM115
    try:
        f.seek(0)
        if sys.platform.startswith("win"):
            import msvcrt

            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        sys.exit(f"another forge run is writing to {folder}; wait for it or use another --out")
    try:
        yield
    finally:
        f.close()


@contextlib.contextmanager
def staged(out):
    """Temporary folder on the same disk as out; removed whatever happens."""
    out = os.path.abspath(out)
    tmp = tempfile.mkdtemp(prefix=".bcf-stage-", dir=os.path.dirname(out))
    try:
        yield tmp
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def owned(out):
    """{relative name: sha256 or None} of the files an earlier Forge run left in out."""
    path = os.path.join(out, manifest.NAME)
    try:
        data = json.load(open(path, encoding="utf-8"))
        return {e["path"]: e["sha256"] for e in data["files"]} | {manifest.NAME: None}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    names = os.listdir(out)
    if "still.json" not in names:  # not a Forge pack: nothing here is ours
        return {}
    return {n: None for n in names if any(fnmatch.fnmatch(n, p) for p in LEGACY)}


def _free_name(out, name, tag):
    stem, ext = os.path.splitext(name)
    n, cand = 1, f"{stem}.{tag}{ext}"
    while os.path.exists(os.path.join(out, cand)):
        n, cand = n + 1, f"{stem}.{tag}{n + 1}{ext}"
    return cand


def publish(stage, out):
    """Replace the old pack in out with the staged one; undo everything if a move fails."""
    prev = os.path.join(out, PREVIOUS)
    keep = os.path.join(out, PREVIOUS + "-new")
    shutil.rmtree(keep, ignore_errors=True)
    os.makedirs(keep)
    ours, new, kept, done = owned(out), sorted(os.listdir(stage)), [], []

    def mv(src, dst):
        os.replace(src, dst)
        done.append((src, dst))

    try:
        for name in sorted(set(ours) | set(new)):
            here = os.path.join(out, name)
            if not os.path.exists(here):
                continue
            sha = ours.get(name)
            mine = name in ours and (sha is None or manifest.sha256(here) == sha)
            if mine:
                mv(here, os.path.join(keep, name))
            else:
                safe = _free_name(out, name, "operator")
                mv(here, os.path.join(out, safe))
                kept.append(safe)
        # ponytail: file by file, not one atomic swap; a power cut here leaves the old pack in
        # .bcf-previous-new. A versioned folder + symlink would close it, Windows permitting.
        for name in new:
            mv(os.path.join(stage, name), os.path.join(out, name))
    except OSError:
        for src, dst in reversed(done):
            os.replace(dst, src)
        shutil.rmtree(keep, ignore_errors=True)
        raise
    if os.listdir(keep):
        shutil.rmtree(prev, ignore_errors=True)
        os.replace(keep, prev)
    else:
        os.rmdir(keep)
    return kept
