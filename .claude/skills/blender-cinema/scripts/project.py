#!/usr/bin/env python3
"""project.json: the single record of a Director-mode project. Pure Python.

python3 project.py --dir projects/puerto status        # stage, choices, what to run next

Stages, in order (each one is a gate the person passes by choosing):
  reference  what it should feel like: images and/or a written north
  blockout   composition and lens, in grey (3-4 candidates)
  looks      lighting, palette and atmosphere on the chosen composition (4 candidates)
  build      the chosen look with the real subject, compared with the reference
  animate    optional: physical motion (car, drone, object) in 2-3 variants, with sound
  deliver    plates and packs (forge) or a film

A stage holds candidates (id, image, blend, scores), a contact sheet, the pick and why.
An optional stage left untouched is passed over; once it has candidates it gates like the rest.
Nothing advances without a pick; every pick, skip and pivot lands in history with its reason.
director.py writes this file; people and Claude read it.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os

STAGES = ["reference", "blockout", "looks", "build", "animate", "deliver"]
OPTIONAL = {"animate"}
VERSION = 1
FILE = "project.json"


class GateError(ValueError):
    """A stage was used out of order or a pick does not exist."""


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def path(d: str) -> str:
    return os.path.join(d, FILE)


def new(d: str, subject: str, north: str = "", pid: str | None = None, **extra) -> dict:
    p = {
        "version": VERSION,
        "id": pid or os.path.basename(os.path.abspath(d)),
        "created": now(),
        "subject": subject,
        "north": north,
        "stage": STAGES[0],
        "stages": {s: {} for s in STAGES},
        "history": [],
    }
    p.update(extra)
    return p


def load(d: str) -> dict:
    f = path(d)
    if not os.path.exists(f):
        raise FileNotFoundError(f)
    with open(f, encoding="utf-8") as fh:
        p = json.load(fh)
    if p.get("version") != VERSION:
        raise GateError(f"{f}: project version {p.get('version')}, this skill reads {VERSION}")
    return p


def save(d: str, p: dict) -> str:
    os.makedirs(d, exist_ok=True)
    tmp = path(d) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(p, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path(d))  # never a half-written project.json
    return path(d)


def log(p: dict, stage: str, event: str, detail: str = "", **extra) -> None:
    p["history"].append({"date": now(), "stage": stage, "event": event, "detail": detail, **extra})


def index(stage: str) -> int:
    if stage not in STAGES:
        raise GateError(f"unknown stage {stage!r}; stages: {', '.join(STAGES)}")
    return STAGES.index(stage)


def require(p: dict, stage: str) -> None:
    """A stage may run once every earlier stage is picked or skipped (an optional stage that was
    never run counts as passed)."""
    for s in STAGES[: index(stage)]:
        st = p["stages"].get(s, {})
        if s in OPTIONAL and not st.get("candidates"):
            continue
        if not (st.get("picked") or st.get("skipped")):
            raise GateError(f"{stage} needs {s} first: pick or skip it (director.py pick/skip)")


def set_candidates(p: dict, stage: str, candidates: list[dict], sheet: str | None = None, **info):
    """Replace the candidates of a stage (a re-run starts the choice over)."""
    require(p, stage)
    ids = [c["id"] for c in candidates]
    if len(set(ids)) != len(ids):
        raise GateError(f"{stage}: duplicate candidate ids {ids}")
    st = p["stages"].setdefault(stage, {})
    round_ = st.get("round", 0) + 1
    st.clear()
    st.update({"round": round_, "candidates": candidates, "sheet": sheet, **info})
    for later in STAGES[index(stage) + 1 :]:  # new options invalidate later choices
        p["stages"][later] = {}
    p["stage"] = stage
    log(p, stage, "candidates", ", ".join(ids), round=round_)


def candidate(p: dict, stage: str, cid: str) -> dict:
    for c in p["stages"].get(stage, {}).get("candidates", []):
        if c["id"].lower() == cid.lower():
            return c
    have = [c["id"] for c in p["stages"].get(stage, {}).get("candidates", [])]
    raise GateError(f"{stage}: no candidate {cid!r}; candidates: {', '.join(have) or 'none yet'}")


def pick(p: dict, stage: str, cid: str, why: str) -> dict:
    if not why.strip():
        raise GateError("say why (--why): the reason is what makes the next choice better")
    c = candidate(p, stage, cid)
    st = p["stages"][stage]
    st.update({"picked": c["id"], "why": why, "picked_at": now()})
    st.pop("skipped", None)
    advance(p, stage)
    log(p, stage, "pick", c["id"], why=why)
    return c


def skip(p: dict, stage: str, why: str) -> None:
    if not why.strip():
        raise GateError("say why (--why) you skip this stage")
    require(p, stage)
    st = p["stages"].setdefault(stage, {})
    st.update({"skipped": True, "why": why})
    advance(p, stage)
    log(p, stage, "skip", why=why)


def pivot(p: dict, what: str, why: str) -> None:
    """Change one thing (the hero, the location...) and keep the rest: recorded, not lost."""
    log(p, p["stage"], "pivot", what, why=why)


def advance(p: dict, stage: str) -> None:
    i = index(stage)
    p["stage"] = STAGES[min(i + 1, len(STAGES) - 1)]


def picked(p: dict, stage: str) -> dict | None:
    st = p["stages"].get(stage, {})
    return candidate(p, stage, st["picked"]) if st.get("picked") else None


def latest_blend(p: dict, before: str) -> str | None:
    """The .blend of the last picked stage before `before` (what the next stage starts from)."""
    for s in reversed(STAGES[: index(before)]):
        c = picked(p, s)
        if c and c.get("blend"):
            return c["blend"]
    return p.get("base_blend")


NEXT = {
    "reference": "director.py reference --dir {d} [--ref img.jpg ...] [--north '...']  "
    "(or: director.py skip --dir {d} --stage reference --why '...')",
    "blockout": "director.py blockout --dir {d}",
    "looks": "director.py looks --dir {d} [--looks a,b,c,d]",
    "build": "director.py build --dir {d} [--subject-file model.glb]",
    "animate": "director.py deliver --dir {d} --move orbit --model higgsfield  "
    "(or first, to make it move: director.py animate --dir {d} --rig vehicle --path pass_by)",
    "deliver": "director.py deliver --dir {d} --move orbit --model higgsfield",
}


def next_step(p: dict, d: str) -> str:
    stage = p["stage"]
    st = p["stages"].get(stage, {})
    if stage == "deliver" and not st.get("done") and picked(p, "animate"):
        return (
            f"director.py deliver --dir {d}  (baked motion -> reference pack: guide clip + depth "
            f"+ mask + camera), or: director.py deliver --dir {d} --film  (render it, with sound)"
        )
    if st.get("candidates") and not st.get("picked"):
        ids = "|".join(c["id"] for c in st["candidates"])
        return f"look at {st.get('sheet') or 'the candidates'}, then: director.py pick --dir {d} --stage {stage} --choice {ids} --why '...'"
    if stage == "deliver" and st.get("done"):
        return "delivered: open the pack README.md"
    return NEXT[stage].format(d=d)


def status_lines(p: dict, d: str) -> list[str]:
    out = [f"project {p['id']}: {p['subject']}", f"  north: {p.get('north') or '-'}"]
    for s in STAGES:
        st = p["stages"].get(s, {})
        mark = ">" if s == p["stage"] else " "
        if st.get("skipped"):
            state = f"skipped ({st.get('why')})"
        elif st.get("picked"):
            state = f"picked {st['picked']}: {st.get('why')}"
        elif st.get("candidates"):
            state = f"{len(st['candidates'])} candidates, waiting for a pick"
        elif st.get("done"):
            state = "done"
        elif s in OPTIONAL:
            state = "- (optional)"
        else:
            state = "-"
        out.append(f" {mark} {s:<9} {state}")
    out.append(f"next: {next_step(p, d)}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", required=True)
    ap.add_argument("action", choices=["status", "json"], nargs="?", default="status")
    a = ap.parse_args()
    p = load(a.dir)
    if a.action == "json":
        print(json.dumps(p, indent=2, ensure_ascii=False))
    else:
        print("\n".join(status_lines(p, a.dir)))


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
