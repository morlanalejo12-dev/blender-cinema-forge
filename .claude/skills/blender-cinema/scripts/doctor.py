#!/usr/bin/env python3
"""Preflight: verifies the full toolchain. Exit 1 on any blocker with --strict."""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import socket
import subprocess
import sys

MIN_BLENDER = (4, 2, 0)
MIN_DISK_GB = 20


def run(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as e:  # noqa: BLE001
        return 1, str(e)


def check_blender():
    exe = shutil.which("blender")
    if not exe:
        return "BLOCKER", "blender not on PATH"
    rc, out = run([exe, "--version"])
    if rc != 0:
        return "BLOCKER", f"blender --version failed: {out[:200]}"
    line = out.splitlines()[0] if out else ""
    nums = [int(n) for n in "".join(c if c.isdigit() else " " for c in line).split()][:3]
    if len(nums) >= 2 and tuple(nums[:2]) < MIN_BLENDER[:2]:
        return "BLOCKER", f"Blender {nums} < {MIN_BLENDER}"
    return "OK", line.strip()


def check_bin(name):
    exe = shutil.which(name)
    return ("OK", exe) if exe else ("BLOCKER", f"{name} not on PATH")


def check_port(port=9876):
    with socket.socket() as s:
        s.settimeout(1.5)
        if s.connect_ex(("127.0.0.1", port)) == 0:
            return "OK", f"listening on {port}"
    return "WARN", f"nothing on {port} — start the addon server in Blender"


def check_disk(path="."):
    free = shutil.disk_usage(path).free / 1e9
    return (
        ("OK", f"{free:.1f} GB free")
        if free >= MIN_DISK_GB
        else ("WARN", f"only {free:.1f} GB free")
    )


def check_uv():
    exe = shutil.which("uv")
    if not exe:
        return "BLOCKER", "uv missing (use the official installer)"
    rc, out = run([exe, "--version"])
    return ("OK", out.strip()) if rc == 0 else ("BLOCKER", "uv broken")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()

    results = {
        "os": (sys.platform, platform.platform()),
        "python": (sys.executable, platform.python_version()),
        "blender": check_blender(),
        "ffmpeg": check_bin("ffmpeg"),
        "ffprobe": check_bin("ffprobe"),
        "uv": check_uv(),
        "mcp_port": check_port(),
        "disk": check_disk(),
    }
    blockers = [k for k, v in results.items() if v[0] == "BLOCKER"]
    for k, (state, detail) in results.items():
        print(f"[{state:7}] {k}: {detail}")
    if a.json:
        with open(a.json, "w") as f:
            json.dump({k: {"state": v[0], "detail": v[1]} for k, v in results.items()}, f, indent=2)
    warns = sum(1 for v in results.values() if v[0] == "WARN")
    print(f"\n{len(blockers)} blocker(s), {warns} warning(s)")
    sys.exit(1 if (blockers and a.strict) else 0)


if __name__ == "__main__":
    main()
