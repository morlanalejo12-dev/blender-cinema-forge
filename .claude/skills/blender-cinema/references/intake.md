# Intake

Six questions at most, each with a default, none that can be inferred. `scripts/intake.py` asks them
and writes `brief.json`, validated against `assets/brief.schema.json`.

| # | Question | Default |
| --- | --- | --- |
| 1 | What is the subject? | none: this one is required |
| 2 | What is the shot for? packshot / hero / establishing / interior / character / abstract | hero |
| 3 | What will the video model do? A verified preset name or "no movement" | no movement |
| 4 | Aspect and target duration? | 16:9, 5 s |
| 5 | What must stay identical? | geometry and light |
| 6 | Brand constraints? Colours, on-screen text | none |

## Rules

- One question per turn. Closed options where they exist (purpose, aspect, preset).
- "I don't know", "no sé" or an empty answer applies the default and moves on.
- Never ask again what the brief already says: pass it as a flag and the question is skipped.
- Question 3 only accepts names from `presets/higgsfield_map.json` with `verified: true`.
- When it ends it prints a one-line summary and the next command, nothing more.

## Purpose to archetype

| Purpose | Archetype (`build_scene.py`) |
| --- | --- |
| packshot | `product_void` |
| hero, character | `portrait_stage` |
| establishing | `landscape_layer` |
| abstract | `abstract_loop` |
| interior | `interior_corridor` |

## Request to flags

Read the request before asking anything: what it says is a flag, not a question.

| The request says | Flag | Why |
| --- | --- | --- |
| "órbita", "orbit", "circle around", "da la vuelta alrededor de" | `--move orbit` | the camera moves; the product stays still (with `--options` the prompt says so) |
| "que gire el producto", "turntable", "spin it" | `--move subject_turntable` | the product spins, the camera is still: no camera options |
| "girar", "rotate" with neither | ask once: camera around, or product spinning? | the two give different shots |
| "lenta", "slow" | the longer length the model takes: `--seconds 10` for Kling | the arcs stay under the slow-orbit limit, so a longer shot gives a wider one |
| "para Kling" | `--model kling` | start/end pair, `image_tail` in `kling.json` |
| "este frasco" plus a file | `--subject-file jar.glb` | the user's model, imported as is |
| "la etiqueta tiene que seguir visible", "keep the logo in view" | `--keep-visible label --options` | start facing the label, compare two orbits, measure the label |
| "30 grados a la izquierda" (the move is known) | `--arc -30` | the direct flow: no options |

Example. "Hacé una órbita lenta alrededor de este frasco para Kling. La etiqueta tiene que seguir
visible." with `jar.glb` gives `--subject "a jar" --subject-file jar.glb --move orbit --model kling
--seconds 10 --keep-visible label --options`. Nothing is left to ask: purpose defaults to packshot, the
lens to the archetype's, the two arcs to the slow-orbit limit.

## Automation

```bash
python3 scripts/intake.py --from-flags --out brief.json --subject "a ceramic vase" --purpose packshot
```

`--from-flags` never prompts; missing answers take their defaults, a missing subject is an error.
