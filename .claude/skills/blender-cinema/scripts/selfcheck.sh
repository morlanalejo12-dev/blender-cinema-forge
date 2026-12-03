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

echo "== intake + simple scenes (5 archetypes) + plate + mask + lint"
python3 "$SK/scripts/intake.py" --from-flags --out "$TMP/brief.json" --subject "a ceramic vase" \
  --purpose packshot >/dev/null || { echo "FAIL: intake"; exit 1; }
for arch in product_void portrait_stage interior_corridor landscape_layer abstract_loop; do
  python3 "$SK/scripts/build_scene.py" --archetype "$arch" --out "$TMP/$arch.blend" --samples 8 >"$TMP/build.log" 2>&1 ||
    { cat "$TMP/build.log"; echo "FAIL: build_scene $arch"; exit 1; }
  blender -b "$TMP/$arch.blend" -P "$SK/scripts/still.py" -- --out "$TMP/plates/$arch" --shot S010 \
    --target plate --long-edge 1280 --samples 8 --mask >"$TMP/still.log" 2>&1 ||
    { tail -20 "$TMP/still.log"; echo "FAIL: still.py $arch"; exit 1; }
  [ -s "$TMP/plates/$arch/mask_0001.png" ] || { echo "FAIL: no mask for $arch"; exit 1; }
  python3 "$SK/scripts/plate_lint.py" "$TMP/plates/$arch/start_0001.png" --profile plate >"$TMP/lint.log" ||
    { cat "$TMP/lint.log"; echo "FAIL: plate_lint $arch"; exit 1; }
  echo "  $arch: $(grep -o 'center YAVG [0-9.]*' "$TMP/lint.log"), mask ok"
done
python3 "$SK/scripts/pack_shot.py" --dir "$TMP/plates/product_void" --move static --subject "a ceramic vase" >/dev/null ||
  { echo "FAIL: pack_shot with mask"; exit 1; }

echo "== forge: your own model, baked moves, four model packs"
blender -b --factory-startup --python-expr \
  "import bpy, sys; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.mesh.primitive_monkey_add(); bpy.ops.export_scene.gltf(filepath=sys.argv[-1])" \
  -- "$TMP/model.glb" >"$TMP/model.log" 2>&1 || { tail -20 "$TMP/model.log"; echo "FAIL: export test model"; exit 1; }
for m in higgsfield kling generic reference; do
  python3 "$SK/scripts/forge.py" --subject "a stone head" --subject-file "$TMP/model.glb" --move orbit \
    --seconds 2 --model "$m" --out "$TMP/forge/$m" >"$TMP/forge.log" 2>&1 ||
    { cat "$TMP/forge.log"; echo "FAIL: forge $m"; exit 1; }
  case "$m" in
    higgsfield) need="start_0001.png mask_0001.png preset.txt" ;;
    kling) need="start_0001.png end_0048.png kling.json" ;;
    generic) need="start_0001.png end_0048.png" ;;
    reference) need="guide.mp4 depth.mp4 mask.mp4 camera.json guide.json" ;;
  esac
  for f in $need prompt.txt negative.txt README.md; do
    [ -s "$TMP/forge/$m/$f" ] || { cat "$TMP/forge.log"; echo "FAIL: forge $m missing $f"; exit 1; }
  done
  echo "  $m: $(grep -o 'carried by [a-z/ _]*' "$TMP/forge.log" | tail -1)"
done
not_black "$TMP/forge/reference/guide.mp4"

echo "== forge --shots: vertical shot list, rack focus"
cat >"$TMP/shots.json" <<'EOF'
{"project": {"title": "t", "duration_s": 2, "aspect": "9:16", "fps": 24, "engine": "CYCLES"},
 "shots": [{"id": "S010", "duration_frames": 48, "lens": 50, "camera_move": "rack_focus",
            "engine": "CYCLES", "samples": 16, "description": "a stone head", "subject_file": "model.glb"}]}
EOF
python3 "$SK/scripts/forge.py" --shots "$TMP/shots.json" --model kling --out "$TMP/batch" >"$TMP/batch.log" 2>&1 ||
  { cat "$TMP/batch.log"; echo "FAIL: forge --shots"; exit 1; }
for f in start_0001.png end_0048.png kling.json; do
  [ -s "$TMP/batch/S010/$f" ] || { cat "$TMP/batch.log"; echo "FAIL: batch missing $f"; exit 1; }
done
grep -o '[0-9.]*% coverage' "$TMP/batch.log" | python3 -c "import sys; c=float(sys.stdin.read().split('%')[0]); print(f'  9:16 subject coverage {c}%'); sys.exit(0 if 3 < c < 60 else 1)" ||
  { echo "FAIL: vertical framing"; exit 1; }

echo "== director: reference, blockout, looks, build with your model, deliver"
D="$TMP/director"
drun() { python3 "$SK/scripts/director.py" "$@" >"$TMP/director.log" 2>&1 || { cat "$TMP/director.log"; echo "FAIL: director $1"; exit 1; }; }
drun init --dir "$D" --subject "a stone head" --purpose packshot --north "museum at night, cold, dramatic" \
  --ref "$ROOT/showcase/calving/poster.jpg"
python3 "$SK/scripts/director.py" looks --dir "$D" >/dev/null 2>&1 && { echo "FAIL: looks ran before a blockout pick"; exit 1; }
drun blockout --dir "$D" --comps A C --long-edge 320 --samples 4
[ -s "$D/blockout/sheet.jpg" ] || { echo "FAIL: no blockout sheet"; exit 1; }
drun pick --dir "$D" --stage blockout --choice C --why "negative space"
drun looks --dir "$D" --looks low_key_rim,sodium_night --long-edge 320 --samples 4
not_black "$D/looks/low_key_rim/start_0001.png"
drun pick --dir "$D" --stage looks --choice low_key_rim --why "one shape against black"
drun build --dir "$D" --subject-file "$TMP/model.glb" --credit "Suzanne, Blender Foundation" --long-edge 640 --samples 8
grep -q "camera moved along its axis" "$TMP/director.log" || { cat "$TMP/director.log"; echo "FAIL: build did not keep the framing"; exit 1; }
grep -q "Suzanne" "$D/build/CREDITS.md" || { echo "FAIL: no credit line"; exit 1; }
drun pick --dir "$D" --stage build --choice final --why "matches"
drun deliver --dir "$D" --move orbit --model kling --seconds 2 --force
for f in start_0001.png end_0048.png kling.json; do
  [ -s "$D/deliver/orbit_kling/$f" ] || { cat "$TMP/director.log"; echo "FAIL: director pack missing $f"; exit 1; }
done
python3 "$SK/scripts/project.py" --dir "$D" | grep -q "deliver   done" || { echo "FAIL: project not delivered"; exit 1; }
echo "  director: $(python3 "$SK/scripts/project.py" --dir "$D" | grep -c picked) stages picked, pack delivered"

echo "== motion: animate variants with sound, pick, deliver the baked move"
drun animate --dir "$D" --rig object --path pass_by --variants calm,normal --long-edge 320
for v in calm normal; do
  [ -s "$D/animate/$v/sound.wav" ] || { cat "$TMP/director.log"; echo "FAIL: no sound for $v"; exit 1; }
  ffprobe -v error -show_entries stream=codec_type -of csv=p=0 "$D/animate/$v/preview.mp4" | grep -q audio \
    || { echo "FAIL: preview $v has no sound"; exit 1; }
done
drun pick --dir "$D" --stage animate --choice normal --why "reads as a pass"
drun deliver --dir "$D" --model kling --force
grep -q "already in the keyframes" "$D/deliver/baked_kling/prompt.txt" || { echo "FAIL: baked prompt"; exit 1; }
[ -n "$(ls "$D"/deliver/baked_kling/end_*.png 2>/dev/null)" ] || { echo "FAIL: baked pack has no end plate"; exit 1; }
echo "  motion: 2 variants with sound, baked pack delivered"

echo "== templates"
for t in "$SK"/templates/*/shotlist.json; do
  python3 "$SK/scripts/plan.py" "$t" >/dev/null || { echo "FAIL: plan $t"; exit 1; }
done

echo "SELFCHECK PASS"
