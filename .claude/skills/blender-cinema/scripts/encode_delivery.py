#!/usr/bin/env python3
"""Encode frames into delivery masters.

Derives the ffmpeg sequence pattern and start number from the real filenames, so
S010_0001.dpx works.

Master = DPX 10-bit with AgX baked by Blender: display-referred, only converted
RGB -> BT.709 YUV, no tonemap. PNG takes the same path. EXR = passes for comp: linear,
so it gets an approximate hable tonemap to BT.709. That is NOT AgX.
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import shutil
import struct
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timing  # noqa: E402

PATTERNS = ("*.exr", "*.dpx", "*.png", "*.tif")
PRORES_PROFILE = "3"  # 422 HQ
LINEAR_EXT = (".exr",)

LINEAR_TO_709 = (
    "format=gbrpf32le,tonemap=tonemap=hable:desat=0,"
    "zscale=tin=linear:pin=bt709:min=gbr:rin=full:t=bt709:p=bt709:m=bt709:r=tv"
)
RGB_TO_709 = "scale=out_color_matrix=bt709:out_range=tv"
TAGS_709 = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]


def frames(d: str) -> list[str]:
    out: list[str] = []
    for p in PATTERNS:
        out += glob.glob(os.path.join(d, p))
    return sorted(out)


def frame_pattern(files: list[str]) -> str:
    """S010_0007.exr -> S010_%04d.exr"""
    name = os.path.basename(files[0])
    m = re.match(r"^(.*?)(\d+)(\.[A-Za-z0-9]+)$", name)
    if not m:
        raise SystemExit(f"cannot derive a frame pattern from {name!r}")
    prefix, digits, ext = m.groups()
    return f"{prefix}%0{len(digits)}d{ext}"


def frame_numbers(files: list[str]) -> list[int]:
    return [int(re.search(r"(\d+)\.[A-Za-z0-9]+$", f).group(1)) for f in files]


def gaps(files: list[str]) -> list[int]:
    nums = frame_numbers(files)
    return [b for a, b in zip(nums, nums[1:], strict=False) if b != a + 1]


def _cstr(f) -> str:
    out = b""
    while (c := f.read(1)) not in (b"", b"\0"):
        out += c
    return out.decode("latin-1")


def exr_channels(path: str) -> list[str]:
    """Channel names of the first part of an OpenEXR file (Blender 5 multilayer is multi-part)."""
    with open(path, "rb") as f:
        if f.read(4) != b"v/1\x01":
            return []
        f.read(4)
        while name := _cstr(f):
            _cstr(f)
            (size,) = struct.unpack("<i", f.read(4))
            data = f.read(size)
            if name == "channels":
                names, i = [], 0
                while data[i : i + 1] not in (b"", b"\0"):
                    j = data.index(b"\0", i)
                    names.append(data[i:j].decode("latin-1"))
                    i = j + 1 + 16
                return names
    return []


def exr_layer(path: str) -> str | None:
    """'ViewLayer.Combined' for a Blender multilayer EXR, None for a plain RGB EXR."""
    for ch in exr_channels(path):
        if ch.endswith(".Combined.R"):
            return ch[: -len(".R")]
    return None


def build_cmd(
    frames_dir, out, fps, audio, kind, pattern="S%04d.png", fmt="png", layer=None, start=1
) -> list[str]:
    pix = "yuv422p10le" if kind == "master" else "yuv420p"
    cmd = ["ffmpeg", "-y", "-hide_banner", "-framerate", str(fps), "-start_number", str(start)]
    if layer:
        cmd += ["-layer", layer]  # decoder option: must come before -i
    cmd += ["-i", os.path.join(frames_dir, pattern)]
    if audio:
        cmd += ["-i", audio]
    vf = LINEAR_TO_709 if fmt == "exr" else RGB_TO_709
    cmd += ["-vf", f"{vf},format={pix}"]
    if kind == "master":
        cmd += ["-c:v", "prores_ks", "-profile:v", PRORES_PROFILE, "-pix_fmt", pix]
        cmd += ["-vendor", "apl0"]
    elif kind == "h264":
        cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", pix]
        cmd += ["-profile:v", "high", "-tune", "film", "-movflags", "+faststart"]
    elif kind == "webm":
        cmd += ["-c:v", "libvpx-vp9", "-crf", "28", "-b:v", "0", "-row-mt", "1", "-pix_fmt", pix]
    cmd += TAGS_709
    if not audio:
        return cmd + ["-an", out]
    if kind == "webm":
        cmd += ["-c:a", "libopus", "-b:a", "192k"]
    else:
        cmd += ["-c:a", "aac", "-b:a", "320k"]
    return cmd + ["-ar", "48000", "-shortest", out]


def contact_sheet(frames_dir, pattern, out, count, fmt="png", layer=None, start=1) -> None:
    step = max(1, count // 16)
    vf = f"select=not(mod(n\\,{step})),scale=480:-1,tile=4x4:padding=8:color=black"
    if fmt == "exr":
        vf = f"{LINEAR_TO_709},{vf}"
    cmd = ["ffmpeg", "-y", "-hide_banner", "-start_number", str(start)]
    if layer:
        cmd += ["-layer", layer]
    cmd += ["-i", os.path.join(frames_dir, pattern), "-vf", vf, "-fps_mode", "vfr"]
    cmd += ["-frames:v", "1", "-pix_fmt", "yuvj420p", out]
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--fps", type=timing.parse_fps, default="24", help="24 or 24000/1001")
    ap.add_argument("--audio")
    ap.add_argument("--animatic", action="store_true")
    a = ap.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found")
    seq = frames(a.frames)
    if not seq:
        sys.exit(f"no frames in {a.frames}")

    pattern = frame_pattern(seq)
    seq = [f for f in seq if f.endswith(os.path.splitext(pattern)[1])]
    start = frame_numbers(seq)[0]
    fmt = "exr" if pattern.lower().endswith(LINEAR_EXT) else "png"
    layer = exr_layer(seq[0]) if fmt == "exr" else None
    if gaps(seq):
        print(f"[warn] {len(gaps(seq))} gap(s) in the sequence; ffmpeg stops at the first one")
    os.makedirs(a.out, exist_ok=True)

    jobs = [("h264", f"{a.name}.mp4")]
    if not a.animatic:
        jobs = [
            ("master", f"{a.name}_master.mov"),
            ("h264", f"{a.name}.mp4"),
            ("webm", f"{a.name}.webm"),
        ]

    import doctor

    wanted = [k for k, _ in jobs] + (["exr"] if fmt == "exr" else [])
    if a.audio:
        wanted += ["audio"] + (["audio_webm"] if not a.animatic else [])
    lacking = doctor.ffmpeg_missing(wanted)
    if lacking:
        sys.exit(f"this ffmpeg lacks {', '.join(lacking)}: install a full build (doctor.py)")
    for kind, fname in jobs:
        target = os.path.join(a.out, fname)
        cmd = build_cmd(a.frames, target, a.fps, a.audio, kind, pattern, fmt, layer, start)
        subprocess.run(cmd, check=True)
        print("wrote", target)

    if not a.animatic:
        sheet = os.path.join(a.out, f"{a.name}_contact.jpg")
        contact_sheet(a.frames, pattern, sheet, len(seq), fmt, layer, start)
        print("wrote", sheet)


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
