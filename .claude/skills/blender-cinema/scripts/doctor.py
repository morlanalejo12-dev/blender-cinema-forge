#!/usr/bin/env python3
"""Preflight: verifies the full toolchain. Exit 1 on any blocker with --strict."""

from __future__ import annotations

import argparse
import json
import os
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


OFFICIAL_MIN = (5, 1)  # Blender Lab MCP server requires Blender 5.1+
BLENDER_VERSION: tuple | None = None


def check_blender():
    global BLENDER_VERSION
    import blenderbin

    exe = blenderbin.find()
    if not exe:
        return "BLOCKER", blenderbin.MISSING
    rc, out = run([exe, "--version"])
    if rc != 0:
        return "BLOCKER", f"blender --version failed: {out[:200]}"
    line = out.splitlines()[0] if out else ""
    nums = [int(n) for n in "".join(c if c.isdigit() else " " for c in line).split()][:3]
    if len(nums) >= 2:
        BLENDER_VERSION = tuple(nums[:2])
        if BLENDER_VERSION < MIN_BLENDER[:2]:
            return "BLOCKER", f"Blender {nums} < {MIN_BLENDER}"
    return "OK", line.strip()


def pick_backend(env: str, version: tuple | None):
    """(state, backend, reason). Both backends listen on 9876, so the port cannot tell
    them apart: the Blender version and BLENDER_MCP_BACKEND decide."""
    env = (env or "auto").lower()
    old = version is not None and version < OFFICIAL_MIN
    if env == "official":
        if old:
            return "BLOCKER", "official", f"Blender Lab MCP needs 5.1+, found {version}"
        return "OK", "official", "BLENDER_MCP_BACKEND=official"
    if env == "ahujasid":
        return "OK", "ahujasid", "BLENDER_MCP_BACKEND=ahujasid"
    if env != "auto":
        return "BLOCKER", env, "BLENDER_MCP_BACKEND must be ahujasid, official or auto"
    if old:
        return "OK", "ahujasid", f"auto: Blender {version} < 5.1 rules out official"
    return "OK", "ahujasid", "auto: port 9876 is shared, defaulting to ahujasid"


def check_backend():
    state, backend, why = pick_backend(
        os.environ.get("BLENDER_MCP_BACKEND", "auto"), BLENDER_VERSION
    )
    return state, f"{backend} ({why})"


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
        "mcp_backend": check_backend(),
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
    import clierr

    clierr.run(main, __file__)
