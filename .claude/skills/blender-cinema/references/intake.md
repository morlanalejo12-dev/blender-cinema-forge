# Intake

Six questions at most, each with a default, none that can be inferred. `scripts/intake.py` asks them
and writes `brief.json`, validated against `assets/brief.schema.json`.

| # | Question | Default |
| --- | --- | --- |
| 1 | What is the subject? | none: this one is required |
| 2 | What is the shot for? packshot / hero / establishing / character / abstract | hero |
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

`interior_corridor` has no intake purpose: pass `--archetype interior_corridor` to `build_scene.py`.

## Automation

```bash
python3 scripts/intake.py --from-flags --out brief.json --subject "a ceramic vase" --purpose packshot
```

`--from-flags` never prompts; missing answers take their defaults, a missing subject is an error.
