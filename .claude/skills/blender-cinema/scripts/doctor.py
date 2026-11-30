#!/usr/bin/env python3
"""Preflight: verifies the toolchain, says how to install what is missing, and can install it.

python3 doctor.py            report; every missing tool comes with its official install command
python3 doctor.py --install  ask before each missing tool, then install it (--yes: no questions)
python3 doctor.py --strict   exit 1 on any blocker (CI)

Required: Python 3.10+, Blender 4.2+, ffmpeg/ffprobe. Optional: uv (only for the live MCP
backend), a GPU Cycles can use (renders are CPU otherwise; forge --engine eevee stays fast).
Installs only from official channels: winget, Homebrew, apt/snap, astral.sh for uv.
"""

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
MIN_PYTHON = (3, 10)
INSTALL = {  # official channels only
    "blender": {
        "win": "winget install -e --id BlenderFoundation.Blender",
        "darwin": "brew install --cask blender",
        "linux": "sudo snap install blender --classic",
    },
    "ffmpeg": {
        "win": "winget install -e --id Gyan.FFmpeg",
        "darwin": "brew install ffmpeg",
        "linux": "sudo apt-get install -y ffmpeg",
    },
    "uv": {
        "win": 'powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"',
        "darwin": "curl -LsSf https://astral.sh/uv/install.sh | sh",
        "linux": "curl -LsSf https://astral.sh/uv/install.sh | sh",
    },
    "python": {
        "win": "winget install -e --id Python.Python.3.12",
        "darwin": "brew install python@3.12",
        "linux": "sudo apt-get install -y python3",
    },
}
INSTALL["ffprobe"] = INSTALL["ffmpeg"]  # same package


def os_key(platform_name=sys.platform):
    return (
        "win"
        if platform_name.startswith("win")
        else ("darwin" if platform_name == "darwin" else "linux")
    )


def install_cmd(tool, platform_name=sys.platform):
    return INSTALL.get(tool, {}).get(os_key(platform_name))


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
        return "WARN", "uv missing: needed only for the live MCP backend, not for plates or packs"
    rc, out = run([exe, "--version"])
    return ("OK", out.strip()) if rc == 0 else ("WARN", "uv broken: reinstall it")


def check_python():
    v = sys.version_info[:2]
    if v < MIN_PYTHON:
        return "BLOCKER", f"Python {v[0]}.{v[1]} < {MIN_PYTHON[0]}.{MIN_PYTHON[1]}"
    return "OK", f"{platform.python_version()} ({sys.executable})"


GPU_PROBE = """
import bpy
p = bpy.context.preferences.addons['cycles'].preferences
for t in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
    try:
        ds = p.get_devices_for_type(t)
    except Exception:
        ds = []
    for d in ds:
        print('BCF_GPU', t, d.name)
"""


def check_gpu():
    import blenderbin

    exe = blenderbin.find()
    if not exe:
        return "WARN", "unknown (no Blender)"
    rc, out = run([exe, "-b", "--factory-startup", "--python-expr", GPU_PROBE])
    gpus = sorted({ln.split(" ", 2)[2] for ln in out.splitlines() if ln.startswith("BCF_GPU")})
    gpus = [g for g in gpus if "CPU" not in g.upper()]
    if gpus:
        return "OK", "Cycles GPU: " + ", ".join(gpus)
    return "WARN", (
        "no GPU Cycles can use: Cycles renders on the CPU (minutes per plate). "
        "Use forge --engine eevee (seconds) or --quality draft; an NVIDIA/AMD driver update "
        "helps only if such a card is installed"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json")
    ap.add_argument("--install", action="store_true", help="offer to install each missing tool")
    ap.add_argument("--yes", action="store_true", help="with --install: do not ask")
    ap.add_argument("--no-gpu", action="store_true", help="skip the GPU probe (it starts Blender)")
    a = ap.parse_args()

    results = {
        "os": (sys.platform, platform.platform()),
        "python": check_python(),
        "blender": check_blender(),
        "ffmpeg": check_bin("ffmpeg"),
        "ffprobe": check_bin("ffprobe"),
        "uv": check_uv(),
        "mcp_port": check_port(),
        "mcp_backend": check_backend(),
        "disk": check_disk(),
    }
    if not a.no_gpu:
        results["gpu"] = check_gpu()
    blockers = [k for k, v in results.items() if v[0] == "BLOCKER"]
    for k, (state, detail) in results.items():
        print(f"[{state:7}] {k}: {detail}")
        cmd = install_cmd(k) if state != "OK" else None
        if cmd:
            print(f"          install: {cmd}")
    missing = [k for k, v in results.items() if v[0] != "OK" and install_cmd(k) and k != "ffprobe"]
    if a.install and missing:
        install(missing, a.yes)
        return main_again()
    if missing and not a.install:
        print()
        print("Install the missing tools: python3 doctor.py --install")
    if a.json:
        with open(a.json, "w") as f:
            json.dump({k: {"state": v[0], "detail": v[1]} for k, v in results.items()}, f, indent=2)
    warns = sum(1 for v in results.values() if v[0] == "WARN")
    print(f"\n{len(blockers)} blocker(s), {warns} warning(s)")
    sys.exit(1 if (blockers and a.strict) else 0)


def install(tools, yes=False):
    for t in tools:
        cmd = install_cmd(t)
        if not yes:
            try:
                ans = input(f"Install {t} now with `{cmd}`? [y/N] ").strip().lower()
            except EOFError:
                ans = ""
            if ans not in ("y", "yes", "s", "si", "sí"):
                print(f"  skipped {t}")
                continue
        print(f"  $ {cmd}")
        rc = subprocess.run(cmd, shell=True).returncode  # noqa: S602 (fixed official commands)
        print(f"  {t}: {'installed' if rc == 0 else f'failed (exit {rc})'}")
    print(
        "Open a new terminal if a tool is still not found: installers update PATH for new shells."
    )


def main_again():
    sys.argv = [a for a in sys.argv if a not in ("--install", "--yes")]
    print()
    print("== after install")
    return main()


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
