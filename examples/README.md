# Examples

Each example runs from the repository root with the commands in its page. What was verified in
Blender is kept apart from what a video provider did; a provider result that has not been generated
says pending.

| Example | What it shows | Verified here | Provider result |
| --- | --- | --- | --- |
| [Jar orbit, two options](jar/README.md) | A slow orbit for Kling that keeps the label in view: a short and a wide arc of the same shot on one sheet, then the pack of the one chosen | options, sheet, pack of A and of B, camera path checked frame by frame | pending |
| [Video comparison](compare/report.html) | `compare.py` on a final video against the approved shot: what matches, what deviates, what cannot be told | report built by `demo_compare.py` from synthetic test images | none: not a generated video |
| [A/B trial](ab/PROTOCOL.md) and [three cases](ab/cases.md) | How to tell whether a Forge pack saves attempts or money: jar orbit, corridor advance and lighthouse ascent | the calculation, on invented numbers (`ab/trials.test.csv`) and the Forge packs of the three cases | pending |
| [Shot list](shotlist.example.json) | One pack per shot with `forge.py --shots` | scaffolded by `selfcheck.sh` | none |

[![Two orbits of the same jar compared on one sheet](jar/sheet.jpg)](jar/README.md)
