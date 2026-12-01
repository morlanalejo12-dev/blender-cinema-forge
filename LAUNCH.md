# Launch kit

Repo: <https://github.com/morlanalejo12-dev/blender-cinema-forge> · Showcase: `showcase/` (before/after videos)

Launch goes out 24 h after the first push. `scripts/schedule_launch.sh` opens every page below,
prefilled; each post is submitted by hand. Order: HN, then Reddit, then X.

## Hacker News

**Title:** Show HN: A Claude Code skill that renders cinematic Blender video

```text
Blender Cinema Forge is an Agent Skill for Claude Code that takes a one-line brief to a graded, QC'd MP4.
It writes a shotlist and lints it (lens/move repeats, render budget) before any geometry exists.
Scenes are driven through MCP for decisions and headless bpy for volume; renders resume per frame.
Color is handled end to end: AgX baked into a DPX 10-bit master, ProRes/H.264/WebM out, LUFS and black-frame QC.
Everything here was rendered on a laptop CPU; templates and scenes are procedural, assets CC0. MIT.
```

## r/blender

**Title:** I made Claude Code drive Blender from shotlist to graded MP4 (turntable demo, CPU render)

```text
Demo GIF up top: glass bottle, amber liquid, light-linked strip lights, 96 frames at 1280x720, 64 samples, Cycles on CPU.
What it does: shotlist + budget lint, procedural scene templates (product, lighthouse at sunset, sci-fi corridor),
camera/light/look presets, resumable renders, DPX 10-bit master with AgX baked, ProRes/H.264/WebM, QC report.
Two things I learned the hard way: Blender writes DPX as linear unless you override the output colorspace,
and in 5.x you set image_settings.media_type before file_format. Feedback on the lighting presets welcome.
```

## r/ClaudeAI

**Title:** A Claude Code skill that renders cinematic Blender video, with gates so it can't fake a result

```text
The skill splits work into phases with gates: shotlist (linted), animatic, pre-final validation, delivery QC.
MCP is used for decisions (inspect, look, small edits); headless bpy for anything repeated.
A selfcheck renders, encodes and QCs three color paths (PNG, multilayer EXR, DPX) and fails on black frames.
Demo is the GIF in the README. Install: four commands, MIT, CC0 assets only.
```

## X thread

1. Blender Cinema Forge: a Claude Code skill that goes from a one-line brief to a graded, QC'd MP4. Demo 👇 [GIF]
2. Step 1 is a shotlist, linted before any geometry: no repeated lens+move, no two static shots, render budget in GPU-minutes.
3. Scenes: procedural templates (product turntable, lighthouse at sunset, sci-fi corridor) + JSON presets for camera, light and look.
4. Color done right: AgX baked into a DPX 10-bit master. Blender writes DPX linear by default; the renderer overrides it.
5. Delivery: ProRes 422 HQ, H.264 CRF 16, WebM, contact sheet; QC checks black frames, freezes, fps and LUFS.
6. MIT, CC0 assets, rendered on a laptop CPU. Repo + tutorial: <https://github.com/morlanalejo12-dev/blender-cinema-forge>

## Discord

```text
Shipped Blender Cinema Forge: a Claude Code skill that drives Blender from shotlist to graded MP4 (MCP + headless bpy).
Linted shotlists, procedural templates, camera/light/look presets, DPX master with AgX baked, QC report. MIT.
GIF + 8-step tutorial: <https://github.com/morlanalejo12-dev/blender-cinema-forge>
```

## Directories

| Where | How |
| --- | --- |
| agentskills.io | Submit the skill folder `.claude/skills/blender-cinema` |
| awesome-claude-code | PR adding one line under Skills |
| awesome-mcp-servers | PR under Clients / Workflows, pointing at the skill (it uses `mcp-for-blender`) |
| mcpservers.org | Submit form, category Creative / 3D |
