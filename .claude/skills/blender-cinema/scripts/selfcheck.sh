#!/usr/bin/env bash
# End-to-end smoke: scaffold, render, encode, QC, assert frames are not black.
# Path A: 16-bit PNG, AgX baked. Path B: multilayer EXR + tonemap. Path C: DPX 10-bit master.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
SK="$ROOT/.claude/skills/blender-cinema"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# 8-bit luma average; limited-range black sits at 16.
yavg() {
  ffmpeg -hide_banner -i "$1" -frames:v 1 \
    -vf "format=yuv420p,signalstats,metadata=print:key=lavfi.signalstats.YAVG" -f null - 2>&1 |
    grep -o 'YAVG=[0-9.]*' | head -1 | cut -d= -f2
}
not_black() {
  local y
  y="$(yavg "$1")"
  python3 -c "import sys; y=float(sys.argv[1] or 0); print(f'  {sys.argv[2]}: YAVG {y:.1f}'); sys.exit(0 if y > 24 else 1)" "${y:-0}" "$(basename "$1")" ||
    { echo "FAIL: black frame $1"; exit 1; }
}
render() {  # render <out> <args...>
  local out="$1"; shift
  blender -b "$TMP/scene.blend" -P "$SK/scripts/render_sequence.py" -- \
    --out "$out" --shot S010 --start 1 --end 2 --percent 10 --samples 8 "$@" >"$TMP/render.log" 2>&1 ||
    { tail -20 "$TMP/render.log"; echo "FAIL: render $*"; exit 1; }
}

echo "== doctor"
python3 "$SK/scripts/doctor.py" --strict

echo "== scaffold"
python3 "$SK/scripts/new_project.py" --brief "$ROOT/examples/shotlist.example.json" \
  --shots "$ROOT/examples/shotlist.example.json" --out "$TMP" >"$TMP/scaffold.log" 2>&1 ||
  { tail -20 "$TMP/scaffold.log"; echo "FAIL: scaffold"; exit 1; }
[ -s "$TMP/scene.blend" ] || { echo "FAIL: no scene.blend"; exit 1; }

echo "== validate"
blender -b "$TMP/scene.blend" -P "$SK/scripts/validate_scene.py" -- --json "$TMP/qc/scene.json" \
  >"$TMP/validate.log" 2>&1 || { grep -E '^\[' "$TMP/validate.log"; echo "FAIL: validate"; exit 1; }

echo "== path A: png"
render "$TMP/renders/png"
not_black "$(ls "$TMP"/renders/png/*.png | head -1)"
python3 "$SK/scripts/encode_delivery.py" --frames "$TMP/renders/png" --out "$TMP/dist" --name a >/dev/null 2>&1 ||
  { echo "FAIL: encode png"; exit 1; }
for f in a_master.mov a.mp4 a.webm a_contact.jpg; do [ -s "$TMP/dist/$f" ] || { echo "FAIL: missing $f"; exit 1; }; done
not_black "$TMP/dist/a.mp4"
python3 "$SK/scripts/qc_report.py" --video "$TMP/dist/a.mp4" --expect-fps 24 >/dev/null || { echo "FAIL: qc png"; exit 1; }

echo "== path B: exr-multilayer"
render "$TMP/renders/exr" --format exr-multilayer
python3 "$SK/scripts/encode_delivery.py" --frames "$TMP/renders/exr" --out "$TMP/dist" --name b --animatic >/dev/null 2>&1 ||
  { echo "FAIL: encode exr"; exit 1; }
not_black "$TMP/dist/b.mp4"
python3 "$SK/scripts/qc_report.py" --video "$TMP/dist/b.mp4" --expect-fps 24 >/dev/null || { echo "FAIL: qc exr"; exit 1; }

echo "== path C: dpx master"
render "$TMP/renders/dpx" --format dpx
not_black "$(ls "$TMP"/renders/dpx/*.dpx | head -1)"
python3 "$SK/scripts/encode_delivery.py" --frames "$TMP/renders/dpx" --out "$TMP/dist" --name c >/dev/null 2>&1 ||
  { echo "FAIL: encode dpx"; exit 1; }
not_black "$TMP/dist/c_master.mov"
python3 "$SK/scripts/qc_report.py" --video "$TMP/dist/c.mp4" --expect-fps 24 >/dev/null || { echo "FAIL: qc dpx"; exit 1; }

echo "== plate: clay 16:9 + plate_lint + pack_shot"
blender -b "$TMP/scene.blend" -P "$SK/scripts/still.py" -- --out "$TMP/packs/S010" --shot S010 \
  --target clay --aspect 16:9 --long-edge 1280 --samples 8 >"$TMP/still.log" 2>&1 ||
  { tail -20 "$TMP/still.log"; echo "FAIL: still.py"; exit 1; }
python3 "$SK/scripts/plate_lint.py" "$TMP"/packs/S010/start_*.png --move orbit >/dev/null ||
  { python3 "$SK/scripts/plate_lint.py" "$TMP"/packs/S010/start_*.png --move orbit; echo "FAIL: plate_lint"; exit 1; }
python3 "$SK/scripts/pack_shot.py" --dir "$TMP/packs/S010" --move orbit --subject "an empty grey studio" >/dev/null ||
  { echo "FAIL: pack_shot"; exit 1; }
for f in prompt.txt preset.txt negative.txt README.md still.json; do
  [ -s "$TMP/packs/S010/$f" ] || { echo "FAIL: pack missing $f"; exit 1; }
done
echo "  pack: $(ls "$TMP/packs/S010" | tr '
' ' ')"

echo "== templates"
for t in "$SK"/templates/*/shotlist.json; do
  python3 "$SK/scripts/plan.py" "$t" >/dev/null || { echo "FAIL: plan $t"; exit 1; }
done

echo "SELFCHECK PASS"
