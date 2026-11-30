#!/usr/bin/env python3
"""Check presets/higgsfield_map.json against the public tiles of higgsfield.ai/camera-controls.

python3 verify_presets.py             fetch the page, exit 1 if a verified preset name is gone
python3 verify_presets.py --offline   structure of the JSON only (CI has no network)
python3 verify_presets.py --html saved_page.html

The page is server-rendered: every tile name is in the raw HTML, so a plain substring match
is enough. A name missing from the page means the preset was renamed or removed; the map
then has to be fixed by hand and verified_at moved.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(HERE, "..", "presets", "higgsfield_map.json")
URL = "https://higgsfield.ai/camera-controls"
MAX_AGE_DAYS = 60
NEEDED = ("preset", "library", "mode", "direction", "verified")


def structure(mapping):
    errs = []
    moves = mapping.get("moves")
    if not isinstance(moves, dict) or not moves:
        return ["no 'moves' object"]
    for key, e in moves.items():
        errs += [f"{key}: missing {f}" for f in NEEDED if f not in e]
        if e.get("verified"):
            if not e.get("preset"):
                errs.append(f"{key}: verified without a preset name")
            try:
                datetime.date.fromisoformat(e.get("verified_at", ""))
            except ValueError:
                errs.append(f"{key}: verified_at {e.get('verified_at')!r} is not YYYY-MM-DD")
    for alias, target in mapping.get("aliases", {}).items():
        if target not in moves:
            errs.append(f"alias {alias} -> {target}: no such move")
    names = {e.get("preset") for e in moves.values()}
    errs += [
        f"hold preset {p!r} not in moves" for p in mapping.get("hold_presets", []) if p not in names
    ]
    return errs


def missing(mapping, html):
    """Verified preset names that the page no longer shows."""
    return sorted(
        f"{key}: {e['preset']}"
        for key, e in mapping["moves"].items()
        if e.get("verified") and e.get("library") == "camera-controls" and e["preset"] not in html
    )


def age_days(entry, today=None):
    """Days since verified_at, or None when the entry has no date."""
    try:
        d = datetime.date.fromisoformat(entry.get("verified_at", ""))
    except ValueError:
        return None
    return ((today or datetime.date.today()) - d).days


def stale_warning(entry, today=None):
    days = age_days(entry, today)
    if days is not None and days > MAX_AGE_DAYS:
        return (
            f"WARN preset {entry.get('preset')!r} was verified {days} days ago "
            f"({entry['verified_at']}); run verify_presets.py before trusting it"
        )
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--offline", action="store_true", help="validate the JSON structure only")
    ap.add_argument("--html", help="check against a saved copy of the page instead of fetching")
    ap.add_argument("--map", default=MAP)
    a = ap.parse_args()

    mapping = json.load(open(a.map, encoding="utf-8"))
    errs = structure(mapping)
    for e in errs:
        print("structure:", e)
    if errs:
        return 1
    if a.offline:
        print(f"structure ok: {len(mapping['moves'])} moves")
        return 0

    if a.html:
        html = open(a.html, encoding="utf-8", errors="replace").read()
    else:
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode("utf-8", "replace")
    gone = missing(mapping, html)
    for g in gone:
        print("gone from the page:", g)
    if gone:
        return 1
    n = sum(1 for e in mapping["moves"].values() if e.get("verified"))
    print(f"ok: {n} verified presets still on {URL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
