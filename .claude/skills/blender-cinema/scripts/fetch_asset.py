#!/usr/bin/env python3
"""Download CC0 assets from Poly Haven / ambientCG with integrity check and manifest."""
from __future__ import annotations
import argparse, hashlib, json, os, sys, urllib.parse, urllib.request

UA = {"User-Agent": "blender-cinema-forge/1.0 (CC0 asset fetcher)"}


def get_json(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def download(url: str, dest: str) -> str:
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    h = hashlib.sha256()
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        while chunk := r.read(1 << 20):
            h.update(chunk)
            f.write(chunk)
    return h.hexdigest()


def polyhaven(kind: str, query: str, limit: int):
    assets = get_json("https://api.polyhaven.com/assets?" + urllib.parse.urlencode({"t": kind}))
    for k, v in [(k, v) for k, v in assets.items() if query.lower() in k.lower()][:limit]:
        print(f"{k}  {v.get('name')}  categories={v.get('categories')}")


def ambientcg(query: str, limit: int):
    q = urllib.parse.urlencode({"type": "Material", "limit": limit, "q": query, "include": "downloadData"})
    for a in get_json(f"https://ambientcg.com/api/v2/full_json?{q}").get("foundAssets", [])[:limit]:
        print(f"{a['assetId']}  {a.get('displayName')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["polyhaven", "ambientcg"], required=True)
    ap.add_argument("--type", default="hdris", help="polyhaven: hdris|textures|models")
    ap.add_argument("--query", required=True)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--id")
    ap.add_argument("--resolution", default="2k")
    ap.add_argument("--out", default="assets")
    ap.add_argument("--search-only", action="store_true")
    a = ap.parse_args()

    if a.search_only or not a.id:
        if a.source == "polyhaven":
            return polyhaven(a.type, a.query, a.limit)
        return ambientcg(a.query, a.limit)

    if a.source == "polyhaven":
        entry = get_json(f"https://api.polyhaven.com/files/{a.id}").get(a.type, {})
        pick = entry.get(a.resolution) or entry.get("1k") or next(iter(entry.values()), {})
        url = (pick.get("blend") or pick.get("gltf") or pick.get("hdri") or {}).get("url")
    else:
        url = f"https://ambientcg.com/get?file={a.id}_{a.resolution.upper()}-JPG.zip"
    if not url:
        sys.exit(f"no downloadable file for {a.id}")

    dest = os.path.join(a.out, os.path.basename(url))
    sha = download(url, dest)
    with open(os.path.join(a.out, "CREDITS.md"), "a") as f:
        f.write(f"- `{os.path.basename(dest)}` — {a.id} — {a.source} — CC0 — sha256:{sha[:16]}\n")
    print(f"saved {dest}\nsha256 {sha}")


if __name__ == "__main__":
    main()
