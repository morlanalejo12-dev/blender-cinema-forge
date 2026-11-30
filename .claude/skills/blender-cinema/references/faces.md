# Faces

`portrait_stage` builds a person from a cylinder and a sphere. The silhouette reads, but the
face is blank, and a video model fills a blank face with whatever it likes. For a face that
holds, bring a head mesh or give the face through reference images.

## Option 1: a head mesh with `--subject-file`

1. Make or get a base head with a written licence. MakeHuman (makehumancommunity.org) is a common
   source; check its licence page for the exported model before using it. Scans from any source
   go through the rules in `assets-and-licensing.md`: no written licence, no entry.
2. Export it as `.glb` (or `.obj`, `.fbx`), one mesh, eyes included.
3. Run forge with it (`S=.claude/skills/blender-cinema/scripts`):

   ```bash
   python3 $S/forge.py --subject "a woman in her thirties, short dark hair" --purpose character \
       --subject-file head.glb --move dolly_in --model reference --out packs/F010
   ```

   It is scaled, placed on the stage and framed like any other subject, and the mask follows it.
4. Make the start plate photoreal with an image model before the video model sees it.

What to expect: the mesh fixes proportions, head angle and where the face sits in the frame.
Skin, hair, eyes and identity come from the image and the prompt.

## Option 2: the face from reference images (Seedance)

For characters that move, keep the grey proxy in Blender and give the face through a reference
sheet, as in `seedance-workflow.md`: the blockout carries camera and timing, the sheet carries
who the person is. This is the route the example blockouts use.

## What does not work

- A procedural face from primitives or metaballs. A metaball head was tried for `portrait_stage`
  (cranium, jaw, brow, nose and ears as eight elements) and read as a caricature: ears floating,
  brow and nose as separate lumps. It was dropped; the sphere stays.
- Lip sync, a specific expression held over a move, or the same identity across shots from the
  mesh alone. Those come from the reference images and the model, and vary per generation.
- A small face in a wide plate. The model invents it.
