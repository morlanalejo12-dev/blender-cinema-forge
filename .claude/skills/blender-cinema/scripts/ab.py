#!/usr/bin/env python3
"""A/B trial: the provider's best native flow against the same flow plus Forge.

python3 ab.py blind trials.csv --out blind --seed 7     anonymous copies for the evaluator
python3 ab.py report trials.csv [--scores blind/scores.csv --key blind-key.csv] [--json ab.json]

The protocol is in examples/ab/PROTOCOL.md. One row of trials.csv per attempt, failed ones too.
Columns: brief, arm (native|forge), attempt, model, version, seconds, resolution, status
(ok|failed), approved (yes|no, empty when the score comes from the blind evaluation), cost_usd,
prep_min, review_min, clip, data (test|real). Rows marked "test" are never mixed with real ones.
Optional, scored per clip and reported apart from approval and cost: camera (pass|deviates|
indeterminate, the overall verdict of compare.py) and deformation (none|minor|blocking).
"""

from __future__ import annotations

import argparse
import csv
import os
import random
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ARMS = ("native", "forge")
COLUMNS = (
    "brief", "arm", "attempt", "model", "version", "seconds", "resolution", "status", "approved",
    "cost_usd", "prep_min", "review_min", "clip", "data",
)  # fmt: skip
EQUAL = ("model", "version", "seconds", "resolution")  # must match between arms of a brief
OPTIONAL = {  # empty = not scored yet
    "camera": ("pass", "deviates", "indeterminate"),
    "deformation": ("none", "minor", "blocking"),
}


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise SystemExit(f"{path}: no rows")
    missing = set(COLUMNS) - set(rows[0])
    if missing:
        raise SystemExit(f"{path}: missing columns {', '.join(sorted(missing))}")
    for i, r in enumerate(rows, 2):
        allowed = {"arm": ARMS, "status": ("ok", "failed"), "approved": ("yes", "no", ""), "data": ("test", "real")}  # fmt: skip
        for k, values in allowed.items():
            if r[k] not in values:
                raise SystemExit(f"{path} line {i}: {k} {r[k]!r} is not one of {values}")
        for k, values in OPTIONAL.items():
            r[k] = (r.get(k) or "").strip()
            if r[k] and r[k] not in values:
                raise SystemExit(f"{path} line {i}: {k} {r[k]!r} is not one of {values} or empty")
            if r[k] and r["status"] == "failed":
                raise SystemExit(f"{path} line {i}: a failed attempt has no clip to score {k} on")
        for k in ("cost_usd", "prep_min", "review_min"):
            try:
                r[k] = float(r[k])
            except (TypeError, ValueError):
                r[k] = -1.0
            if not 0 <= r[k] < 1e9:
                raise SystemExit(f"{path} line {i}: {k} must be a number >= 0")
        if r["status"] == "failed" and r["approved"] == "yes":
            raise SystemExit(f"{path} line {i}: a failed attempt cannot be approved")
    kinds = {r["data"] for r in rows}
    if len(kinds) > 1:
        raise SystemExit(f"{path}: test and real rows are mixed; use one file for each")
    return rows


def fairness(rows):
    """Differences between the arms that make the comparison unfair."""
    errs = []
    for brief in sorted({r["brief"] for r in rows}):
        arms = {a: [r for r in rows if r["brief"] == brief and r["arm"] == a] for a in ARMS}
        if not all(arms.values()):
            errs.append(f"{brief}: one arm has no attempts")
            continue
        for k in EQUAL:
            seen = [sorted({r[k] for r in arms[a]}) for a in ARMS]
            if seen[0] != seen[1] or len(seen[0]) != 1:
                errs.append(f"{brief}: {k} differs (native {seen[0]}, forge {seen[1]})")
    return errs


def summarise(rows, minute_usd=0.0):
    out = {}
    for arm in ARMS:
        mine = [r for r in rows if r["arm"] == arm]
        briefs = {r["brief"] for r in mine}
        won = {r["brief"] for r in mine if r["approved"] == "yes"}
        money = sum(r["cost_usd"] for r in mine)
        minutes = sum(r["prep_min"] + r["review_min"] for r in mine)
        total = money + minutes * minute_usd
        out[arm] = {
            "briefs": len(briefs),
            "attempts": len(mine),
            "failed_attempts": sum(r["status"] == "failed" for r in mine),
            "approved_shots": len(won),
            "approval_rate": len(won) / len(briefs) if briefs else None,
            "generation_usd": round(money, 4),
            "minutes": round(minutes, 2),
            "total_usd": round(total, 4),
            # with zero approvals there is no cost per approved shot: never 0 and never infinity
            "cost_per_approved_usd": round(total / len(won), 4) if won else None,
            "zero_approvals": not won,
            # per clip, apart from approval: a clip can keep the camera and still deform
            **{
                k: {v: sum(r[k] == v for r in mine) for v in (*values, "")}
                for k, values in OPTIONAL.items()
            },
        }
    return out


def blind(rows, out, key_path, seed):
    """Copies under random names. The key goes to its own file, outside the evaluator's folder."""
    if os.path.commonpath([os.path.abspath(out), os.path.abspath(key_path)]) == os.path.abspath(
        out
    ):
        raise SystemExit("the key must be outside the evaluator's folder")
    if os.path.exists(out) and os.listdir(out):
        raise SystemExit(f"{out} is not empty; use a new folder")
    ready = [r for r in rows if r["status"] == "ok" and r["clip"]]
    missing = [r["clip"] for r in ready if not os.path.isfile(r["clip"])]
    if missing or not ready:
        raise SystemExit(f"clips not found: {', '.join(missing) or 'no row has a clip'}")
    random.Random(seed).shuffle(ready)
    os.makedirs(out, exist_ok=True)
    key = []
    for i, r in enumerate(ready, 1):
        name = f"clip_{i:03d}{os.path.splitext(r['clip'])[1].lower()}"
        shutil.copyfile(r["clip"], os.path.join(out, name))
        key.append((name, r["brief"], r["arm"], r["attempt"]))
    with open(key_path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([("file", "brief", "arm", "attempt"), *key])
    with open(os.path.join(out, "scores.csv"), "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(
            [("file", "brief", "approved", "reason"), *((k[0], k[1], "", "") for k in key)]
        )
    return key


def apply_scores(rows, scores_path, key_path):
    """Fill approved from the blind scores."""
    with open(key_path, encoding="utf-8-sig", newline="") as f:
        key = {r["file"]: (r["brief"], r["arm"], r["attempt"]) for r in csv.DictReader(f)}
    with open(scores_path, encoding="utf-8-sig", newline="") as f:
        scores = {r["file"]: r["approved"] for r in csv.DictReader(f)}
    open_ = [n for n in key if scores.get(n) not in ("yes", "no")]
    if open_:
        raise SystemExit(f"not scored yes/no: {', '.join(open_)}")
    by_row = {key[n]: scores[n] for n in key}
    for r in rows:
        r["approved"] = by_row.get((r["brief"], r["arm"], r["attempt"]), "no")
    return rows


def main():
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog=__doc__.split("\n", 2)[2],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("blind")
    b.add_argument("trials")
    b.add_argument("--out", required=True)
    b.add_argument("--key", default="blind-key.csv", help="who is who; keep it from the evaluator")
    b.add_argument("--seed", type=int, default=1)
    r = sub.add_parser("report")
    r.add_argument("trials")
    r.add_argument("--scores")
    r.add_argument("--key")
    r.add_argument("--minute-usd", type=float, default=0.0, help="price of one minute of work")
    r.add_argument("--json")
    a = ap.parse_args()
    rows = load(a.trials)
    if a.cmd == "blind":
        print(f"{len(blind(rows, a.out, a.key, a.seed))} clips in {a.out}; key in {a.key}")
        return 0
    if bool(a.scores) != bool(a.key):
        sys.exit("--scores and --key go together")
    if a.scores:
        apply_scores(rows, a.scores, a.key)
    if any(x["status"] == "ok" and not x["approved"] for x in rows):
        sys.exit("some attempts have no approved yes/no: score them or pass --scores and --key")
    unfair, res = fairness(rows), summarise(rows, a.minute_usd)
    kind = rows[0]["data"]
    if kind == "test":
        print("TEST DATA: these numbers check the calculation, they say nothing about Forge.")
    for x in unfair:
        print(f"[unfair] {x}")
    for arm, s in res.items():
        cost = "no approved shot, so no cost per approved shot" if s["zero_approvals"] else (
            f"{s['cost_per_approved_usd']:.2f} USD per approved shot")  # fmt: skip
        rate = "no briefs" if s["approval_rate"] is None else f"{s['approval_rate']:.0%} approved"
        print(
            f"{arm:7} {s['approved_shots']}/{s['briefs']} shots ({rate}), {s['attempts']} attempts, "
            f"{s['failed_attempts']} failed, {s['total_usd']:.2f} USD total, {cost}"
        )
        for k, values in OPTIONAL.items():
            if any(s[k][v] for v in values):
                counts = ", ".join(f"{s[k][v]} {v}" for v in values)
                print(f"        {k}: {counts}, {s[k]['']} clips not scored")
    if a.json:
        import manifest

        doc = {"schema": "bcf.ab/1", "data": kind, "minute_usd": a.minute_usd, "unfair": unfair, "arms": res}  # fmt: skip
        manifest.write_json(a.json, doc)
    return 1 if unfair else 0


if __name__ == "__main__":
    import clierr

    sys.exit(clierr.run(main, __file__))
