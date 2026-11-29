# Assets

## Clean sources (no sign-up, no key)

| Source | What | Licence |
| --- | --- | --- |
| polyhaven.com | HDRIs, PBR, scanned models | CC0 |
| ambientcg.com | Materials, HDRIs | CC0 |
| poly.pizza | Low-poly models | CC0 / CC-BY |
| kenney.nl | Props, UI, audio | CC0 |
| Wikimedia Commons | Reference, textures | public domain / CC-BY |
| NASA / ESA | Skies, planetary terrain | public domain |
| freesound.org | Foley (filter for CC0) | CC0 / CC-BY |
| pixabay.com | Music and ambience | Pixabay licence |

## Attribution required

Sketchfab (CC-BY), Mixamo (free with an Adobe account), Incompetech (CC-BY). The line goes into
`CREDITS.md` when the asset is imported, not at the end.

## Forbidden

Mirrors such as Softpedia or CNET for binaries. `.exe` installers from download sites. Models without a
declared licence. 512 px packs for 4K shots.

## Flow

```bash
python3 scripts/fetch_asset.py --source polyhaven --type hdris --query sunset --search-only
python3 scripts/fetch_asset.py --source polyhaven --type hdris --query sunset --id kloofendal_48d_partly_cloudy --resolution 2k
```

Check the sha256 in `CREDITS.md` and open the asset in Blender before using it.

## Golden rule

No written licence, no entry.
