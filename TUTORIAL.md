# Tutorial: from zero to a start plate

In a hurry? One command does all of it:

```bash
python3 .claude/skills/blender-cinema/scripts/forge.py --subject "a ceramic vase" --move orbit --out packs/S010
```

The steps below are what it runs, one at a time, so you can see and change each one.

Eight steps, under ten minutes on a laptop CPU. Commands run from the repository root with
`S=.claude/skills/blender-cinema`.

## 1. Requirements

```bash
python3 $S/scripts/doctor.py --strict
```

**You should see** `0 blocker(s)`: Blender 4.2+, ffmpeg, ffprobe and uv found, free disk space. If
something is missing, `prompts/install.md` installs it with the official package managers. MCP is
optional for this flow: every step below is headless.

## 2. Intake

```bash
python3 $S/scripts/intake.py --out brief.json --subject "a ceramic vase" --purpose packshot
```

**You should see** four more questions (move, aspect, what stays identical, brand), one at a time, each
with its default. Press Enter or answer "don't know" to accept it. It ends with a one-line summary
and the next command. Rules and defaults: `$S/references/intake.md`.

## 3. Scene

```bash
python3 $S/scripts/build_scene.py --archetype product_void --brief brief.json --out scene.blend
```

**You should see** `[budget] product_void: 3/4 objects, 3/3 materials, 3/3 lights`, the value of each
depth layer and `built product_void (simple)`. If a layer is too close to its neighbour or the scene is
over budget, the build fails, saves nothing and says what to change.

## 4. Start plate and mask

```bash
blender -b scene.blend -P $S/scripts/still.py -- --out packs/S010 --shot S010 --target plate --aspect 16:9 --mask
```

**You should see** `plate start frame 1`, `mask frame 1 ... coverage` and `wrote still.json`. The plate is
a neutral 16-bit PNG (AgX, no look, no grain); the mask is the subject in white on black. Try
`--target clay` to judge shape and motion without materials.

## 5. Lint the plate

```bash
python3 $S/scripts/plate_lint.py packs/S010/start_0001.png --profile plate --move static
```

**You should see** the centre YAVG, the crushed and clipped percentages and `PLATE OK`. Use
`--profile packshot` for an intentional black background. A failure names the problem: fix the render,
not the threshold.

## 6. Pack

```bash
python3 $S/scripts/pack_shot.py --dir packs/S010 --move static --subject "a ceramic vase on a plinth"
```

**You should see** `pack ready`. The folder now has the plate, the mask, `prompt.txt`, `preset.txt`,
`negative.txt`, `README.md` and `still.json`. With a start/end pair of a baked move, the preset switches
to the `Static` hold and the prompt stops describing the camera: never two moves.

## 7. Upload

Open your image-to-video tool, upload `start_0001.png` (and the mask if it takes one), pick the preset
named in `preset.txt`, paste `prompt.txt` and, if available, `negative.txt`. Preset names were verified
on higgsfield.ai/camera-controls on 2026-11-28; check the UI before trusting them.

## 8. Judge the result

Watch for the failures in `$S/references/higgsfield.md`: subject morphing, edge warping, camera drift,
label change, flicker. Each one has a fix in the render, not in the prompt.

## A finished film instead

Write a shotlist, lint it with `plan.py`, render with `render_sequence.py --format dpx`, encode with
`encode_delivery.py` and check with `qc_report.py`. Details in `$S/SKILL.md`, phases 2 and 8–12.

## What to look at when something goes wrong

| Symptom | Look first at |
| --- | --- |
| `doctor` with a BLOCKER | the binary is on PATH and answers `--version` |
| Build FAIL budget | merge objects or share materials; `--detail rich` lifts the budget |
| Build FAIL contrast | lighten or darken one layer by ≥ 0.25 |
| `PLATE FAIL` crushed | lift the floor or the world, or `--profile packshot` for a black background |
| Mask empty | subject objects must be named `SUBJECT*` (or pass `--subject PREFIX`) |
| Everything else | `bash $S/scripts/selfcheck.sh` and `$S/references/troubleshooting.md` |
