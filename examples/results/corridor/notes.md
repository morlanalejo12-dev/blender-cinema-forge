# corridor

model: Higgsfield image-to-video, Camera Controls
preset: Dolly In
date: TODO(human)
credits: TODO(human)
verdict: TODO(human)

Both inputs use the same Blender scene, camera position, lighting and render settings. The pack uses a 24 mm lens. The control uses 35 mm. This pilot tests how input framing affects a Dolly In. Both arms use Forge imagery.

1. Upload `pack/start_0001.png` for one arm and `control.png` for the other. Randomize the order.
2. Use the same `pack/prompt.txt`, Dolly In preset, five-second duration, model version, aspect, resolution and seed if supported. Record the values and credits for both attempts.
3. Review clips under blind labels at the start, midpoint and end. Score each criterion pass/fail: forward movement without a lateral turn, straight pillars and ceiling strip, doorway aligned behind the cube. Record first failure time, ties and total attempts.
4. Infer only the effect of these two plates for this shot. Use the [multi-brief protocol](../../ab/PROTOCOL.md) to estimate approval rate or cost.

To reproduce the control, load `pack/scene.blend`, change the active camera lens to 35 mm and render frame 1 with `still.py --target plate --engine eevee --long-edge 1280 --samples 32 --aspect 16:9`. The pack records the other parameters in `still.json`.
