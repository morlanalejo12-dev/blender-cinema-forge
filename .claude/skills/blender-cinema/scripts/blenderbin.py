"""Find the Blender executable without asking the user to edit PATH.

Order: $BLENDER, `blender` on PATH, then the usual install folders (newest version first).
"""

from __future__ import annotations

import glob
import os
import re
import shutil
import sys

MISSING = (
    "Blender not found: install Blender 4.2+ or set BLENDER to its executable "
    '(e.g. BLENDER="C:/Program Files/Blender Foundation/Blender 4.2/blender.exe")'
)


def _version(path):
    m = re.findall(r"(\d+)\.(\d+)", path)
    return tuple(map(int, m[-1])) if m else (0, 0)


def candidates(platform=sys.platform, env=os.environ):
    if platform.startswith("win"):
        roots = [env.get("ProgramFiles", r"C:\Program Files"), env.get("ProgramFiles(x86)", "")]
        pats = [
            os.path.join(r, "Blender Foundation", "Blender*", "blender.exe") for r in roots if r
        ]
        pats.append(
            os.path.join(env.get("LOCALAPPDATA", ""), "Programs", "Blender*", "blender.exe")
        )
        steam = os.path.join(
            env.get("ProgramFiles(x86)", ""),
            "Steam",
            "steamapps",
            "common",
            "Blender",
            "blender.exe",
        )
        pats.append(steam)
    elif platform == "darwin":
        pats = [
            "/Applications/Blender*.app/Contents/MacOS/Blender",
            os.path.expanduser("~/Applications/Blender*.app/Contents/MacOS/Blender"),
        ]
    else:
        pats = [
            "/snap/bin/blender",
            "/opt/blender*/blender",
            os.path.expanduser("~/blender*/blender"),
            os.path.expanduser("~/.local/bin/blender"),
        ]
    found = [p for pat in pats for p in glob.glob(pat)]
    return sorted(set(found), key=_version, reverse=True)


def find():
    """Path to blender, or None."""
    env = os.environ.get("BLENDER")
    if env and os.path.isfile(env):
        return env
    exe = shutil.which("blender")
    if exe:
        return exe
    found = [p for p in candidates() if os.path.isfile(p)]
    return found[0] if found else None


def require():
    """Path to blender, or exit with one actionable line."""
    exe = find()
    if not exe:
        sys.exit(MISSING)
    return exe


if __name__ == "__main__":
    print(require())  # exit 1 with the install hint when Blender is missing
