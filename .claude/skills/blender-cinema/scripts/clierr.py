"""One actionable line instead of a bare traceback. BCF_DEBUG=1 shows the traceback.

Every script ends with clierr.run(main, __file__).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error


def hint(e: BaseException) -> str:
    if isinstance(e, FileNotFoundError):
        what = e.filename or "a file or program"
        return f"{what} not found: check the path, run the previous step, or `doctor.py --strict` for tools"
    if isinstance(e, subprocess.CalledProcessError):
        cmd = e.cmd[0] if isinstance(e.cmd, list) else e.cmd
        return (
            f"{cmd} exited with code {e.returncode}: run the same command by hand to see its output"
        )
    if isinstance(e, json.JSONDecodeError):
        return (
            f"invalid JSON at line {e.lineno}: fix the file or regenerate it with the previous step"
        )
    if isinstance(e, urllib.error.URLError):
        return "network error: check the connection and the asset id (Poly Haven / ambientCG)"
    if isinstance(e, KeyError):
        return f"missing name {e}: check object or field names (a typo, or the step that creates it did not run)"
    if isinstance(e, PermissionError):
        return "permission denied: pick an output folder you can write to"
    return (
        "unexpected error: run `doctor.py --strict`, then retry with BCF_DEBUG=1 for the traceback"
    )


def run(main, script: str):
    try:
        return main()
    except (SystemExit, KeyboardInterrupt):
        raise
    except Exception as e:  # noqa: BLE001 - this is the single place that turns errors into a message
        if os.environ.get("BCF_DEBUG"):
            raise
        name = os.path.basename(script)
        print(f"ERROR {name}: {type(e).__name__}: {e}", file=sys.stderr)
        print(f"  hint: {hint(e)}", file=sys.stderr)
        sys.exit(1)
