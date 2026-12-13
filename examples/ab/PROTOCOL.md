# A/B trial: native flow against native flow plus Forge

The question: does a team need fewer attempts or less money to approve a shot when it uses Forge?
Nothing here answers it yet. `trials.test.csv` holds invented numbers that only check the calculation.
A 25 % saving is a hypothesis to test with real material, not a result.

## Set up, before the first generation

1. Write the briefs (10 or more) and what "approved" means for each one. Do not change them later.
2. Arm `native`: the best flow the provider offers, used by someone who knows it. Arm `forge`: the
   same flow plus a Forge pack.
3. Keep equal in both arms: brief, model and version, source materials, duration, resolution, maximum
   budget per shot and retry rules (for example: up to 4 attempts, stop at the first approval).
4. Toss a coin for which arm goes first in each brief.
5. Use only materials whose rights you can show. Send a scene to a provider only with the owner's OK.

## While it runs

One row in `trials.csv` per attempt, failed ones included: cost, minutes of preparation, minutes of
review, the clip file. An attempt that returned an error is `status=failed` and still costs what it cost.
Two optional columns score each clip apart from approval: `camera` (pass, deviates or indeterminate,
the overall verdict of `compare.py`) and `deformation` (none, minor or blocking). The report counts
them per arm. [Three cases](cases.md) for Higgsfield and Kling say what each one looks for.

## Evaluate blind

```bash
python3 .claude/skills/blender-cinema/scripts/ab.py blind trials.csv --out blind --key blind-key.csv --seed 7
```

Give the evaluator the `blind` folder and the rubric, never the key. The rubric is the same for every
clip, yes or no: the framing matches the brief; the camera move matches; the cut is where agreed; the
subject keeps its shape, label and proportions; nothing has to be explained to the client. A clip is
approved with five yes. The evaluator did not make the clips. The copies keep the pixels, so a visible
watermark or a different style can still give an arm away: write it down.

## Report

```bash
python3 .claude/skills/blender-cinema/scripts/ab.py report trials.csv --scores blind/scores.csv --key blind-key.csv --minute-usd 0.5 --json ab.json
```

Total cost per approved shot = (generation + minutes x price of a minute) / approved shots. An arm with
no approvals has no cost per approved shot and the report says so. `[unfair]` lines mean that the arms
were not equal: fix it or discard that brief. With few briefs, a difference can be luck.

Check the calculation, without spending anything:

```bash
python3 .claude/skills/blender-cinema/scripts/ab.py report examples/ab/trials.test.csv
```
