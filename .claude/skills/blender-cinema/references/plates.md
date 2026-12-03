# Plates and packs

For image-to-video models, or one shot with one camera move. The deliverable is a plate (a neutral
keyframe the video model animates), a mask and a prompt pack.
Commands run from the skill folder.

## Fast path: one command

When the user wants a plate or pack and gave the subject (and maybe a model file), run the chain
instead of the steps below, then report what it printed:

```bash
python3 scripts/forge.py --subject "a glass perfume bottle" --purpose packshot --move orbit \
    --model higgsfield --out packs/S010 [--subject-file bottle.glb] [--quality final]
python3 scripts/forge.py --shots shotlist.json --model kling --out packs   # one pack per shot
python3 scripts/forge.py --scene live.blend --subject-prefix Vase --subject "a vase" --out packs/S010
```

`--model higgsfield|kling|generic|reference` picks the pack; `--carry preset|pair|guide` picks what
moves the camera (one thing only). Which to choose, and what each pack holds:
`references/video-models.md`. If a step fails, forge stops and prints that step's message: fix it there
and rerun. A shot's own values win over the project's, then the command
line, then defaults; `--override name` makes the command line win. When the user brings back a final video,
run `compare.py` and report its verdict as printed, indeterminate included.
Use the steps below when the user wants control over one of them.

**Live Blender (MCP).** When the user built or opened the scene in their running Blender, do not
rebuild it: save a copy through the MCP and forge that copy. The user's own file stays untouched.

1. `execute_blender_code`: `bpy.ops.wm.save_as_mainfile(filepath=r"<out>/live.blend", copy=True)`.
2. Ask which objects are the subject unless their names share an obvious prefix.
3. `forge.py --scene <out>/live.blend --subject-prefix <prefix> --subject "..." --move ... --out <out>`.

The scene needs an active camera. `--scene` also works with `--shots` (same scene, one move per shot).

## 1. Intake (gate G1)

Interview the user with `references/intake.md`: six questions at most, one per turn, each with a
default, closed options where they exist. "I don't know" applies the default. Never ask what the
request already says: pass it as a flag. End by writing the brief:

```bash
python3 scripts/intake.py --out brief.json --subject "..." --purpose packshot   # asks only what is missing
```

It prints a one-line summary and the next command. The purpose picks the archetype.

## 2. Scene (gate G2)

```bash
python3 scripts/build_scene.py --archetype product_void --brief brief.json --out scene.blend
```

Archetypes: `product_void`, `portrait_stage`, `interior_corridor`, `landscape_layer`, `abstract_loop`.
Simple mode fails the build, and saves nothing, when it goes over the archetype's budget (objects,
materials, lights), uses texture nodes, scatter or displacement, or when background, midground and
subject are less than 0.25 apart in value. Subject objects are named `SUBJECT*`. `--detail rich` loads
the full template scene (product, corridor, landscape) without budget.

## 3. Framing and look

Framing is solved, not eyeballed: `scripts/framing.py` and `references/forced-perspective.md`
(vertical sensor = width × res_y / res_x; `apply_preset.py --subject OBJ --fill 0.6`). Leave margin
for the move (`references/higgsfield.md`). Colour management: **AgX**, exposure locked. Presets in
`presets/` (camera, light, look).

## 4. Baked moves

- Baked moves for plates: `python3 scripts/move.py --scene scene.blend --move dolly_in --seconds 5 --out moved.blend`
  (every frame keyed, judder limit enforced, `references/video-models.md`).
- Speeds, holds and rigs per move: `references/camera-moves.md`.

## 5. Keyframe plates (gate G3)

The default deliverable is a **plate**: a neutral keyframe the video model animates. No baked grain,
vignette or bloom (the model amplifies them). Clay is first class.

```bash
blender -b scene.blend -P scripts/still.py -- --out packs/S010 --shot S010 --target plate --mask
python3 scripts/plate_lint.py packs/S010/start_0001.png --profile plate|clay|packshot --move <move>
```

Targets `plate` / `clay` / `control`, aspects from a closed list, `--pair` for start/end, `--mask` for
the subject mask. Full guide: `references/higgsfield.md`.

For a model that takes a reference video, render the guide clip from the moved scene:

```bash
blender -b moved.blend -P scripts/guide.py -- --out packs/S010 --depth --mask
```

`guide.mp4`, `depth.mp4`, `mask.mp4` and `camera.json` (Blender and OpenCV conventions, intrinsics).

## 6. Delivery pack (gate G4)

```bash
python3 scripts/pack_shot.py --dir packs/S010 --move orbit --subject "..." --keep "shape, label, lighting" --model higgsfield
```

`--model kling` writes `kling.json` (documented fields only), `--model reference` needs the guide clip,
`--model generic` puts the move in the prompt.

Pack = plate(s), mask, `prompt.txt`, `preset.txt`, `negative.txt`, `README.md`, `still.json`. Preset
names in `presets/higgsfield_map.json` were verified on higgsfield.ai/camera-controls on 2026-11-28;
catalogs change, so re-verify before trusting them. Report the plate_lint result.
