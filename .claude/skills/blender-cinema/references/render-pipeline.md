# Render

## Engine

Cycles for finals. EEVEE only for previz or an impossible deadline. Never mix engines in one film.

## Samples

Hero 256–512, mid 128, background 64. OIDN denoise with albedo and normal. Adaptive threshold 0.02.

## Clamping

`sample_clamp_indirect` 10, `blur_glossy` 0.5, `max_bounces` 8. Residual fireflies are cleaned in
comp, not by raising samples.

## Output

Default deliverable: a **plate** from `still.py` (16-bit PNG, AgX without a look, no compositor), plus an
optional `--mask`. For a finished film only: master with `render_sequence.py --format dpx` (DPX 10-bit
with AgX baked, the encoder only converts RGB to BT.709 YUV); review as 16-bit PNG on the same path;
compositing with `--format exr-multilayer` (beauty, diffuse, glossy, transmission, emission, mist,
cryptomatte). EXR is linear: the encoder applies an approximate Hable tonemap, which is not AgX.

## GPU

OptiX (NVIDIA), HIP (AMD), Metal (Apple). `blender -b --factory-startup` to avoid broken add-ons.
4K with 8 bounces needs 8 GB+ of VRAM.

## Resume

`render_sequence.py` skips frames that already exist. Never delete a half-rendered sequence.

## Budget

Measure one frame before the final. `minutes = frame_time * frames / 60`. If it is over, lower
background samples, not the final resolution.
