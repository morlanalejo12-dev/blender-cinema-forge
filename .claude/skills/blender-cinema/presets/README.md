# Presets

Camera rigs, light schemes, looks and the Higgsfield preset map. All JSON, all starting points: the
brief decides.

```bash
python3 scripts/apply_preset.py --scene scene.blend --camera orbit_clean --light golden_hour
```

`higgsfield_map.json` maps each move to a preset verified on higgsfield.ai/camera-controls, with the
date it was checked. A preset does not replace judgement: if the shot needs something else, change the
preset, not the shot.
