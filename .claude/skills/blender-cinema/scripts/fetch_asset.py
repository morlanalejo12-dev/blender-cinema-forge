#!/usr/bin/env python3
"""Download CC0 assets from Poly Haven / ambientCG, with a record of what was obtained.

Poly Haven publishes an md5 and a size per file: both are checked. ambientCG publishes no hash, so
its sha256 is only a fingerprint of the local file. CREDITS.md and assets.json record the source,
license, resolution asked for, resolution obtained and how the file was verified.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request

UA = {"User-Agent": "blender-cinema-forge/1.0 (CC0 asset fetcher)"}
TYPE_KEYS = {
    "hdris": ("hdri",),
    "textures": ("textures", "mtlx"),
    "models": ("blend", "gltf", "fbx"),
}
FILE_KEYS = ("blend", "gltf", "fbx", "hdri", "hdr", "textures", "mtlx")


HOSTS = {"polyhaven": ("dl.polyhaven.org",), "ambientcg": ("ambientcg.com",)}
MAX_BYTES = 2 << 30


def allowed(url, source):
    u = urllib.parse.urlsplit(url)
    host = u.hostname or ""
    return u.scheme == "https" and any(host == h or host.endswith("." + h) for h in HOSTS[source])


class OfficialOnly(urllib.request.HTTPRedirectHandler):
    def __init__(self, source):
        self.source = source

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl, self.source):
            raise SystemExit(f"redirect to {urllib.parse.urlsplit(newurl).hostname} refused")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get_json(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def download(url: str, dest: str, source: str, md5=None, size=None, opener=None) -> str:
    """Save url to dest and return its sha256. dest only changes when everything matches."""
    if not allowed(url, source):
        raise SystemExit(f"{url}: not an official {source} address")
    opener = opener or urllib.request.build_opener(OfficialOnly(source))
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    h, m, got, part = hashlib.sha256(), hashlib.md5(usedforsecurity=False), 0, dest + ".part"
    try:
        req = urllib.request.Request(url, headers=UA)
        with opener.open(req, timeout=180) as r, open(part, "wb") as f:
            while chunk := r.read(1 << 20):
                got += len(chunk)
                if got > MAX_BYTES:
                    raise SystemExit(f"{url}: over {MAX_BYTES >> 30} GB, stopped")
                h.update(chunk)
                m.update(chunk)
                f.write(chunk)
        if size and got != size:
            raise SystemExit(f"{url}: {got} bytes, the source declares {size}")
        if md5 and m.hexdigest() != md5:
            raise SystemExit(f"{url}: md5 differs from the one the source publishes")
        os.replace(part, dest)
    finally:
        if os.path.exists(part):
            os.remove(part)
    return h.hexdigest()


def search(kind: str, query: str, limit: int):
    assets = get_json("https://api.polyhaven.com/assets?" + urllib.parse.urlencode({"t": kind}))
    hits = [(k, v) for k, v in assets.items() if query.lower() in k.lower()][:limit]
    for k, v in hits:
        print(f"{k}  {v.get('name')}  {v.get('categories')}")
    if not hits:
        print("no results")


def ambientcg(query: str, limit: int):
    q = urllib.parse.urlencode({"type": "Material", "limit": limit, "q": query})
    for a in get_json(f"https://ambientcg.com/api/v2/full_json?{q}").get("foundAssets", [])[:limit]:
        print(f"{a['assetId']}  {a.get('displayName')}")


def polyhaven_file(asset_id: str, kind: str, res: str) -> dict | None:
    """{url, md5, size, resolution} of the file closest to what was asked for."""
    files = get_json(f"https://api.polyhaven.com/files/{asset_id}")
    for key in TYPE_KEYS.get(kind, ()) + FILE_KEYS:
        entry = files.get(key)
        if not isinstance(entry, dict):
            continue
        for r in (res, "1k", *entry.keys()):
            node = entry.get(r)
            if not isinstance(node, dict):
                continue
            for leaf in node.values():
                if isinstance(leaf, dict) and leaf.get("url"):
                    return {"resolution": r, **{k: leaf.get(k) for k in ("url", "md5", "size")}}
    return None


def record(out, entry):
    path = os.path.join(out, "assets.json")
    known = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    known = [e for e in known if e["file"] != entry["file"]] + [entry]
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(known, f, indent=2)
    os.replace(path + ".tmp", path)
    with open(os.path.join(out, "CREDITS.md"), "a", encoding="utf-8") as f:
        f.write(
            f"- `{entry['file']}`: {entry['id']}, {entry['source']}, {entry['license']}, "
            f"{entry['resolution_obtained']} (asked {entry['resolution_requested']}), "
            f"{entry['verified']}, sha256 fingerprint {entry['sha256']}\n"
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["polyhaven", "ambientcg"], required=True)
    ap.add_argument("--type", default="hdris", choices=list(TYPE_KEYS))
    ap.add_argument("--query", required=True)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--id")
    ap.add_argument("--resolution", default="2k")
    ap.add_argument("--out", default="assets")
    ap.add_argument("--search-only", action="store_true")
    a = ap.parse_args()

    if a.search_only or not a.id:
        if a.source == "polyhaven":
            return search(a.type, a.query, a.limit)
        return ambientcg(a.query, a.limit)

    if not re.fullmatch(r"[A-Za-z0-9_-]+", a.id) or not re.fullmatch(r"\d+k", a.resolution.lower()):
        sys.exit("--id takes letters, numbers, - and _; --resolution looks like 2k")
    if a.source == "polyhaven":
        got = polyhaven_file(a.id, a.type, a.resolution)
    else:
        name = f"{a.id}_{a.resolution.upper()}-JPG.zip"
        got = {"url": f"https://ambientcg.com/get?file={name}", "resolution": a.resolution}
    if not got:
        sys.exit(f"no downloadable file for {a.id}")
    if got["resolution"] != a.resolution:
        print(f"WARN {a.resolution} does not exist for {a.id}: getting {got['resolution']}")

    url = got["url"]
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    dest = os.path.join(a.out, os.path.basename(q["file"][0] if "file" in q else url.split("?")[0]))
    sha = download(url, dest, a.source, got.get("md5"), got.get("size"))
    entry = {
        "file": os.path.basename(dest),
        "id": a.id,
        "source": a.source,
        "url": url,
        "license": "CC0",
        "resolution_requested": a.resolution,
        "resolution_obtained": got["resolution"],
        "verified": "md5 published by the source"
        if got.get("md5")
        else "not verified: no published hash",
        "sha256": sha,
    }
    record(a.out, entry)
    print(f"saved {dest}\n{entry['verified']}\nsha256 fingerprint {sha}")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
