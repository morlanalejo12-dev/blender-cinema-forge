# <img src="docs/media/forge-mark.svg" width="42" height="42" alt=""> Blender Cinema Forge

**Camera previsualization in Blender for Higgsfield, Kling and reference-to-video workflows.** Compose the shot in 3D, bake the move, then export the reference frames, masks and motion guides your video model can use.

[Install Forge](INSTALL.md) · [Make your first shot](TUTORIAL.md) · [Documentation](docs/README.md) · [Watch the films](https://morlanalejo12-dev.github.io/blender-cinema-forge/)

## From blockout to film

| Blender preview | Final frame |
| :--- | :--- |
| [![Blender blockout showing the kayak below the glacier](docs/media/calving-preview.webp)](https://morlanalejo12-dev.github.io/blender-cinema-forge/) | [![The same kayak and glacier in the finished shot](docs/media/calving-final.webp)](showcase/calving/before-after.mp4) |

**Calving** · 15 seconds · One continuous shot. At four seconds, the kayak sits low against the ice wall in both frames. The blockout sets the camera height, the kayak’s path and the moment the glacier breaks. [Compare the frames interactively](https://morlanalejo12-dev.github.io/blender-cinema-forge/) · [Read the shot breakdown](showcase/README.md#calving)

## Quickstart

Install [Blender, Python and FFmpeg](INSTALL.md). From the repository root, render an orbit around the built-in subject:

```sh
python .claude/skills/blender-cinema/scripts/forge.py --subject "a ceramic vase" --move orbit --model kling --engine eevee --out packs/S010
```

Open `packs/S010/README.md` for the upload settings, start frame and end frame. To frame your own object, add `--subject-file path/to/asset.glb`. Forge renders locally. The upload is a separate step.

## Choose a reference pack

| What you want to direct | Mode | What to use |
| --- | --- | --- |
| A move from Higgsfield Camera Controls | `--model higgsfield` | Upload the start frame and select the preset named in `preset.txt`. |
| The start and end compositions in Kling | `--model kling` | Supply the image pair and apply the fields from `kling.json`. |
| Camera timing and staging throughout a shot | `--model reference` | Supply a look frame and `guide.mp4`. The pack also includes depth, mask and camera data. |
| A shot for another image-to-video model | `--model generic` | Use the start frame, the end frame if supported, and the prompt. |

For model-specific exceptions and supported moves, see the [model guide](.claude/skills/blender-cinema/references/video-models.md).

## More films

| [Ascent](showcase/README.md#ascent) | [Retake](showcase/README.md#retake) | [Floodline](showcase/README.md#floodline) |
| :--- | :--- | :--- |
| [![Rocket launch from a sea platform](docs/media/ascent-final.webp)](showcase/ascent/before-after.mp4) | [![Desert-town game cinematic](docs/media/retake-final.webp)](showcase/retake/before-after.mp4) | [![Night sequence at a hydroelectric dam](docs/media/floodline-final.webp)](showcase/floodline/before-after.mp4) |
| **33 s** · A continuous climb. The previz drives 21 seconds before the extension. | **30 s** · Seven cuts across first-person, third-person and free-camera views. | **30 s** · Ten shots staged for a 21:9 frame. |

## Working with Forge

- **Direct a sequence.** Pass `--shots shotlist.json` to render one pack per shot. [Example shot list](examples/shotlist.example.json)
- **Work stage by stage.** Run scene building, camera animation, plate rendering and packing individually. [Workflow and script reference](docs/README.md#run-individual-stages)
- **Check a plate before uploading.** Inspect levels, clipping, aspect ratio and composition margins. [First-shot tutorial](TUTORIAL.md)

[MIT license](LICENSE) · [Credits](docs/README.md#credits) · [Contributing](CONTRIBUTING.md)
