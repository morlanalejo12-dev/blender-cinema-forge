#!/usr/bin/env python3
"""Encode rendered frames into delivery masters + contact sheet."""
from __future__ import annotations
import argparse, glob, json, os, shutil, subprocess, sys

PATTERNS = ("*.exr", "*.png", "*.jpg", "*.tif")
PRORES_PROFILE = "3"  # 422 HQ


def frames(d: str) -> list[str]:
    out: list[str] = []
    for p in PATTERNS:
        out += glob.glob(os.path.join(d, p))
    return sorted(out)


def probe(path: str) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", path],
                       capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[:400])
    return json.loads(p.stdout)


def build_cmd(frames_dir: str, out: str, fps: int, audio: str | None, kind: str) -> list[str]:
    src = ["-framerate", str(fps), "-start_number", "1", "-i", os.path.join(frames_dir, "S%04d.exr")]
    cmd = ["ffmpeg", "-y", "-hide_banner", *src]
    if audio:
        cmd += ["-i", audio]
    if kind == "master":
        cmd += ["-c:v", "prores_ks", "-profile:v", PRORES_PROFILE, "-pix_fmt", "yuv422p10le",
                "-vendor", "apl0", "-color_primaries", "bt709", "-color_trc", "bt709"]
    elif kind == "h264":
        cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                "-profile:v", "high", "-tune", "film", "-movflags", "+faststart"]
    elif kind == "webm":
        cmd += ["-c:v", "libvpx-vp9", "-crf", "28", "-b:v", "0", "-row-mt", "1", "-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "320k", "-ar", "48000"] if audio else ["-an"]
    cmd += [out]
    return cmd


def contact_sheet(frames_dir: str, out: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-i",
                    os.path.join(frames_dir, "S%04d.exr"), "-vf",
                    "fps=1/2,scale=480:-1,tile=4x4:padding=8:color=black",
                    "-frames:v", "1", out], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--audio")
    ap.add_argument("--animatic", action="store_true")
    a = ap.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found")
    os.makedirs(a.out, exist_ok=True)
    if not frames(a.frames):
        sys.exit(f"no frames in {a.frames}")

    jobs = [("h264", f"{a.name}.mp4")]
    if not a.animatic:
        jobs = [("master", f"{a.name}_master.mov"), ("h264", f"{a.name}.mp4"), ("webm", f"{a.name}.webm")]

    for kind, fname in jobs:
        target = os.path.join(a.out, fname)
        subprocess.run(build_cmd(a.frames, target, a.fps, a.audio, kind), check=True)
        print("wrote", target)

    if not a.animatic:
        contact_sheet(a.frames, os.path.join(a.out, f"{a.name}_contact.jpg"))
        print("wrote contact sheet")


if __name__ == "__main__":
    main()
