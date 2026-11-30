# Gates

## G1 — Brief and shotlist

- [ ] `brief.json` written by `intake.py` and valid
- [ ] Subject, purpose, move, aspect and duration stated
- [ ] No two consecutive shots with the same lens and move (`plan.py`)
- [ ] Render estimate within budget
- [ ] Every asset has a licence line

## G2 — Scene

- [ ] `build_scene.py` within budget for its archetype (simple mode)
- [ ] Background, midground and subject at least 0.25 apart in value
- [ ] Subject readable as a silhouette, with margin for the move

## G3 — Plate

- [ ] `plate_lint.py` passes with the right profile (`plate`, `clay` or `packshot`)
- [ ] Level horizon, correct headroom
- [ ] Mask covers the subject only
- [ ] One test frame at final settings reviewed

## G4 — Pack (or film)

- [ ] `pack_shot.py` wrote prompt, preset, negative and README
- [ ] Preset name verified, no double move (hold preset on a baked move)
- [ ] One carrier for the camera: preset, start/end pair or guide clip (`references/video-models.md`)
- [ ] Reference packs: guide clip between 2 and 15 s, or checked against the model's own limit
- [ ] Film only: `qc_report.py` without blockers, −14 LUFS ±2, credits written
