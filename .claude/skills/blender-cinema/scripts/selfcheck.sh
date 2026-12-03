#!/usr/bin/env bash
# End-to-end smoke: scaffold, render, encode, QC, assert frames are not black.
# Path A: 16-bit PNG, AgX baked. Path B: multilayer EXR + tonemap. Path C: DPX 10-bit master.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
SK="$ROOT/.claude/skills/blender-cinema"
TMP="$(mktemp -d)"
# Windows (Git Bash): python3 is often missing or the Store stub, Blender is often not on PATH
PY="${PYTHON:-}"
for c in python3 python py; do
  [ -n "$PY" ] && break
  "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null && PY="$c"
done
[ -n "$PY" ] || { echo "FAIL: no Python 3.10+ (python3, python or py)"; exit 1; }
BL="${BLENDER:-$("$PY" "$SK/scripts/blenderbin.py")}" || { echo "FAIL: Blender not found"; exit 1; }
if command -v cygpath >/dev/null; then TMP="$(cygpath -m "$TMP")"; fi  # native tools need C:/...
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
  "$PY" -c "import sys; y=float(sys.argv[1] or 0); print(f'  {sys.argv[2]}: YAVG {y:.1f}'); sys.exit(0 if y > 24 else 1)" "${y:-0}" "$(basename "$1")" ||
    { echo "FAIL: black frame $1"; exit 1; }
}
render() {  # render <out> <args...>
  local out="$1"; shift
  "$BL" -b "$TMP/scene.blend" -P "$SK/scripts/render_sequence.py" -- \
    --out "$out" --shot S010 --start 1 --end 2 --percent 10 --samples 8 "$@" >"$TMP/render.log" 2>&1 ||
    { tail -20 "$TMP/render.log"; echo "FAIL: render $*"; exit 1; }
}

echo "== doctor"
"$PY" "$SK/scripts/doctor.py" --strict

echo "== scaffold"
"$PY" "$SK/scripts/new_project.py" --brief "$ROOT/examples/shotlist.example.json" \
  --shots "$ROOT/examples/shotlist.example.json" --out "$TMP" >"$TMP/scaffold.log" 2>&1 ||
  { tail -20 "$TMP/scaffold.log"; echo "FAIL: scaffold"; exit 1; }
[ -s "$TMP/scene.blend" ] || { echo "FAIL: no scene.blend"; exit 1; }

echo "== validate"
"$BL" -b "$TMP/scene.blend" -P "$SK/scripts/validate_scene.py" -- --json "$TMP/qc/scene.json" \
  >"$TMP/validate.log" 2>&1 || { grep -E '^\[' "$TMP/validate.log"; echo "FAIL: validate"; exit 1; }

echo "== path A: png"
render "$TMP/renders/png"
not_black "$(ls "$TMP"/renders/png/*.png | head -1)"
"$PY" "$SK/scripts/encode_delivery.py" --frames "$TMP/renders/png" --out "$TMP/dist" --name a >/dev/null 2>&1 ||
  { echo "FAIL: encode png"; exit 1; }
for f in a_master.mov a.mp4 a.webm a_contact.jpg; do [ -s "$TMP/dist/$f" ] || { echo "FAIL: missing $f"; exit 1; }; done
not_black "$TMP/dist/a.mp4"
"$PY" "$SK/scripts/qc_report.py" --video "$TMP/dist/a.mp4" --expect-fps 24 >/dev/null || { echo "FAIL: qc png"; exit 1; }

echo "== path B: exr-multilayer"
render "$TMP/renders/exr" --format exr-multilayer
"$PY" "$SK/scripts/encode_delivery.py" --frames "$TMP/renders/exr" --out "$TMP/dist" --name b --animatic >/dev/null 2>&1 ||
  { echo "FAIL: encode exr"; exit 1; }
not_black "$TMP/dist/b.mp4"
"$PY" "$SK/scripts/qc_report.py" --video "$TMP/dist/b.mp4" --expect-fps 24 >/dev/null || { echo "FAIL: qc exr"; exit 1; }

echo "== path C: dpx master"
render "$TMP/renders/dpx" --format dpx
not_black "$(ls "$TMP"/renders/dpx/*.dpx | head -1)"
"$PY" "$SK/scripts/encode_delivery.py" --frames "$TMP/renders/dpx" --out "$TMP/dist" --name c >/dev/null 2>&1 ||
  { echo "FAIL: encode dpx"; exit 1; }
not_black "$TMP/dist/c_master.mov"
"$PY" "$SK/scripts/qc_report.py" --video "$TMP/dist/c.mp4" --expect-fps 24 >/dev/null || { echo "FAIL: qc dpx"; exit 1; }

echo "== plate: clay 16:9 + plate_lint + pack_shot"
"$BL" -b "$TMP/scene.blend" -P "$SK/scripts/still.py" -- --out "$TMP/packs/S010" --shot S010 \
  --target clay --aspect 16:9 --long-edge 1280 --samples 8 >"$TMP/still.log" 2>&1 ||
  { tail -20 "$TMP/still.log"; echo "FAIL: still.py"; exit 1; }
"$PY" "$SK/scripts/plate_lint.py" "$TMP"/packs/S010/start_*.png --move orbit >/dev/null ||
  { "$PY" "$SK/scripts/plate_lint.py" "$TMP"/packs/S010/start_*.png --move orbit; echo "FAIL: plate_lint"; exit 1; }
"$PY" "$SK/scripts/pack_shot.py" --dir "$TMP/packs/S010" --move orbit --subject "an empty grey studio" >/dev/null ||
  { echo "FAIL: pack_shot"; exit 1; }
for f in prompt.txt preset.txt negative.txt README.md still.json; do
  [ -s "$TMP/packs/S010/$f" ] || { echo "FAIL: pack missing $f"; exit 1; }
done
echo "  pack: $(ls "$TMP/packs/S010" | tr '
' ' ')"

echo "== intake + simple scenes (5 archetypes) + plate + mask + lint"
"$PY" "$SK/scripts/intake.py" --from-flags --out "$TMP/brief.json" --subject "a ceramic vase" \
  --purpose packshot >/dev/null || { echo "FAIL: intake"; exit 1; }
for arch in product_void portrait_stage interior_corridor landscape_layer abstract_loop; do
  "$PY" "$SK/scripts/build_scene.py" --archetype "$arch" --out "$TMP/$arch.blend" --samples 8 >"$TMP/build.log" 2>&1 ||
    { cat "$TMP/build.log"; echo "FAIL: build_scene $arch"; exit 1; }
  "$BL" -b "$TMP/$arch.blend" -P "$SK/scripts/still.py" -- --out "$TMP/plates/$arch" --shot S010 \
    --target plate --long-edge 1280 --samples 8 --mask >"$TMP/still.log" 2>&1 ||
    { tail -20 "$TMP/still.log"; echo "FAIL: still.py $arch"; exit 1; }
  [ -s "$TMP/plates/$arch/mask_0001.png" ] || { echo "FAIL: no mask for $arch"; exit 1; }
  "$PY" "$SK/scripts/plate_lint.py" "$TMP/plates/$arch/start_0001.png" --profile plate >"$TMP/lint.log" ||
    { cat "$TMP/lint.log"; echo "FAIL: plate_lint $arch"; exit 1; }
  echo "  $arch: $(grep -o 'center YAVG [0-9.]*' "$TMP/lint.log"), mask ok"
done
"$PY" "$SK/scripts/pack_shot.py" --dir "$TMP/plates/product_void" --move static --subject "a ceramic vase" >/dev/null ||
  { echo "FAIL: pack_shot with mask"; exit 1; }

echo "== forge: your own model, baked moves, four model packs"
"$BL" -b --factory-startup --python-expr \
  "import bpy, sys; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.mesh.primitive_monkey_add(); bpy.ops.export_scene.gltf(filepath=sys.argv[-1])" \
  -- "$TMP/model.glb" >"$TMP/model.log" 2>&1 || { tail -20 "$TMP/model.log"; echo "FAIL: export test model"; exit 1; }
for m in higgsfield kling generic reference; do
  "$PY" "$SK/scripts/forge.py" --subject "a stone head" --subject-file "$TMP/model.glb" --move orbit \
    --seconds 2 --model "$m" --out "$TMP/forge/$m" >"$TMP/forge.log" 2>&1 ||
    { cat "$TMP/forge.log"; echo "FAIL: forge $m"; exit 1; }
  case "$m" in
    higgsfield) need="start_0001.png mask_0001.png preset.txt" ;;
    kling) need="start_0001.png end_0048.png kling.json" ;;
    generic) need="start_0001.png end_0048.png" ;;
    reference) need="guide.mp4 depth.mp4 mask.mp4 camera.json guide.json seedance.json" ;;
  esac
  for f in $need prompt.txt negative.txt README.md; do
    [ -s "$TMP/forge/$m/$f" ] || { cat "$TMP/forge.log"; echo "FAIL: forge $m missing $f"; exit 1; }
  done
  echo "  $m: $(grep -o 'carried by [a-z/ _]*' "$TMP/forge.log" | tail -1)"
done
not_black "$TMP/forge/reference/guide.mp4"
python3 "$SK/scripts/guide_check.py" "$TMP/forge/reference" || { echo "FAIL: guide_check"; exit 1; }
python3 "$SK/scripts/manifest.py" "$TMP/forge/reference" --verify || { echo "FAIL: manifest"; exit 1; }

echo "== compare: demo"
python3 "$SK/scripts/demo_compare.py" --out "$TMP/demo" >"$TMP/demo.log" ||
  { cat "$TMP/demo.log"; echo "FAIL: demo_compare"; exit 1; }
tail -1 "$TMP/demo.log"

echo "== forge --shots: vertical shot list, rack focus"
cat >"$TMP/shots.json" <<'EOF'
{"project": {"title": "t", "duration_s": 2, "aspect": "9:16", "fps": 24, "engine": "CYCLES"},
 "shots": [{"id": "S010", "duration_frames": 48, "lens": 50, "camera_move": "rack_focus",
            "engine": "CYCLES", "samples": 16, "description": "a stone head", "subject_file": "model.glb"}]}
EOF
"$PY" "$SK/scripts/forge.py" --shots "$TMP/shots.json" --model kling --out "$TMP/batch" >"$TMP/batch.log" 2>&1 ||
  { cat "$TMP/batch.log"; echo "FAIL: forge --shots"; exit 1; }
for f in start_0001.png end_0048.png kling.json; do
  [ -s "$TMP/batch/S010/$f" ] || { cat "$TMP/batch.log"; echo "FAIL: batch missing $f"; exit 1; }
done
grep -o '[0-9.]*% coverage' "$TMP/batch.log" | "$PY" -c "import sys; c=float(sys.stdin.read().split('%')[0]); print(f'  9:16 subject coverage {c}%'); sys.exit(0 if 3 < c < 60 else 1)" ||
  { echo "FAIL: vertical framing"; exit 1; }

echo "== blockout: blockkit + camrig scene, camcheck, previz, kit"
"$BL" -b --factory-startup --python-exit-code 1 -P "$ROOT/examples/blockouts/calving.py" --   --out "$TMP/calving.blend" >"$TMP/blockout.log" 2>&1 || { tail -20 "$TMP/blockout.log"; echo "FAIL: blockout build"; exit 1; }
"$BL" -b "$TMP/calving.blend" --python-exit-code 1 -P "$SK/scripts/camcheck.py" -- --subject PADDLER   >"$TMP/camcheck.log" 2>&1 || { grep camcheck "$TMP/camcheck.log"; echo "FAIL: camcheck"; exit 1; }
echo "  $(grep -o 'worst: .*' "$TMP/camcheck.log")"
"$BL" -b "$TMP/calving.blend" --python-exit-code 1 -P "$SK/scripts/previz.py" -- --out "$TMP/kit/previz/previz.mp4"   --start 200 --end 247 --percent 10 --samples 2 >"$TMP/previz.log" 2>&1 || { tail -20 "$TMP/previz.log"; echo "FAIL: previz"; exit 1; }
for f in previz.mp4 previz_first.png previz_contact.jpg; do
  [ -s "$TMP/kit/previz/$f" ] || { echo "FAIL: previz missing $f"; exit 1; }
done
not_black "$TMP/kit/previz/previz_first.png"
"$PY" "$SK/scripts/kit.py" "$ROOT/examples/blockouts/calving.json" --out "$TMP/kit" --zip >/dev/null || { echo "FAIL: kit"; exit 1; }
[ -s "$TMP/kit/calving_kit.zip" ] || { echo "FAIL: no kit zip"; exit 1; }

echo "== templates"
for t in "$SK"/templates/*/shotlist.json; do
  "$PY" "$SK/scripts/plan.py" "$t" >/dev/null || { echo "FAIL: plan $t"; exit 1; }
done

echo "SELFCHECK PASS"
