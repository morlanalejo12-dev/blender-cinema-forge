#!/usr/bin/env python3
"""Delivery QC: black frames, freezes, loudness, stream spec. Exit 1 on blockers."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from fractions import Fraction

TARGET_LUFS = -14.0
LUFS_TOL = 2.0


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return (p.stdout or "") + (p.stderr or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--json")
    ap.add_argument("--expect-fps", type=lambda v: float(Fraction(v)), help="24 or 24000/1001")
    a = ap.parse_args()

    findings, blockers = [], 0
    raw = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            a.video,
        ]
    )
    info = json.loads(raw or "{}")
    v = next((s for s in info.get("streams", []) if s["codec_type"] == "video"), None)
    aud = next((s for s in info.get("streams", []) if s["codec_type"] == "audio"), None)
    if not v:
        findings.append({"severity": "BLOCKER", "code": "no_video", "message": "no video stream"})
        blockers += 1
    else:
        if a.expect_fps:
            rate = float(Fraction(v.get("r_frame_rate", "0/1")))
            if abs(rate - a.expect_fps) > 0.01:
                findings.append(
                    {"severity": "BLOCKER", "code": "fps", "message": v.get("r_frame_rate")}
                )
                blockers += 1
        if v.get("pix_fmt") not in ("yuv420p", "yuv422p10le", "yuv444p"):
            findings.append({"severity": "WARN", "code": "pix_fmt", "message": v.get("pix_fmt")})

    black = re.findall(
        r"black_start:([\d.]+) black_end:([\d.]+)",
        run(
            [
                "ffmpeg",
                "-hide_banner",
                "-i",
                a.video,
                "-vf",
                "blackdetect=d=0.1:pix_th=0.10",
                "-an",
                "-f",
                "null",
                "-",
            ]
        ),
    )
    if len(black) > 2:
        findings.append(
            {
                "severity": "BLOCKER",
                "code": "black_frames",
                "message": f"{len(black)} black segments",
            }
        )
        blockers += 1
    freeze = re.findall(
        r"freeze_duration: ([\d.]+)",
        run(
            [
                "ffmpeg",
                "-hide_banner",
                "-i",
                a.video,
                "-vf",
                "freezedetect=n=0.003:d=0.5",
                "-an",
                "-f",
                "null",
                "-",
            ]
        ),
    )
    if freeze:
        findings.append({"severity": "WARN", "code": "frozen", "message": f"{len(freeze)} freezes"})

    if aud:
        out = run(
            ["ffmpeg", "-hide_banner", "-i", a.video, "-af", "ebur128=peak=true", "-f", "null", "-"]
        )
        m = re.findall(r"I:\s*(-?[\d.]+) LUFS", out)
        if m:
            lufs = float(m[-1])
            sev = "OK" if abs(lufs - TARGET_LUFS) <= LUFS_TOL else "BLOCKER"
            findings.append({"severity": sev, "code": "loudness", "message": f"{lufs} LUFS"})
            blockers += sev == "BLOCKER"
    else:
        findings.append({"severity": "WARN", "code": "no_audio", "message": "no audio stream"})

    for f in findings:
        print(f"[{f['severity']:7}] {f['code']}: {f['message']}")
    if a.json:
        with open(a.json, "w") as fh:
            json.dump({"video": a.video, "blockers": blockers, "findings": findings}, fh, indent=2)
    print(f"\n{blockers} blocker(s)")
    sys.exit(1 if blockers else 0)


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
