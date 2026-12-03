#!/usr/bin/env python3
"""Six-question intake that writes brief.json. Pure Python.

python3 intake.py --out brief.json                          # interactive, one question at a time
python3 intake.py --out brief.json --from-flags --subject "a glass bottle" --purpose packshot

Every question has a default except the subject. "don't know", "no sé" or an empty answer
applies the default. Anything passed as a flag is never asked again.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCHEMA = os.path.join(SKILL, "assets", "brief.schema.json")
sys.path.insert(0, HERE)
import timing  # noqa: E402

MAP = os.path.join(SKILL, "presets", "higgsfield_map.json")
DONT_KNOW = {"", "?", "idk", "dont know", "don't know", "no se", "no sé", "default"}
NO_MOVE = "no movement"
ARCHETYPE = {
    "packshot": "product_void",
    "hero": "portrait_stage",
    "establishing": "landscape_layer",
    "character": "portrait_stage",
    "abstract": "abstract_loop",
}
QUESTIONS = [  # (field, question, default, closed options or None)
    ("subject", "What is the subject?", None, None),
    (
        "purpose",
        "What is the shot for?",
        "hero",
        ["packshot", "hero", "establishing", "character", "abstract"],
    ),
    ("move", 'What will the video model do? A preset name or "no movement".', NO_MOVE, None),
    ("aspect", "Aspect?", "16:9", ["16:9", "9:16", "1:1", "4:5", "2.39:1", "21:9"]),
    ("duration_s", "Target duration in seconds?", 5, None),
    ("keep", "What must stay identical?", "geometry and light", None),
    ("brand", "Brand constraints (colors, on-screen text)?", "none", None),
]


def verified_presets():
    with open(MAP, encoding="utf-8") as f:
        moves = json.load(f)["moves"].values()
    return sorted({m["preset"] for m in moves if m.get("verified") and m.get("preset")})


def normalize(field, raw, default, options):
    """Turn one answer into a value; raise ValueError with an actionable message."""
    text = str(raw).strip() if raw is not None else ""
    if text.lower() in DONT_KNOW:
        if default is None:
            raise ValueError("the subject has no default: describe what is in the shot")
        text = str(default)
    if options and text not in options:
        raise ValueError(f"{text!r} is not one of: {', '.join(options)}")
    if field == "duration_s":
        if isinstance(raw, bool):
            raise ValueError(f"{raw!r} is not a number of seconds")
        try:
            v = float(text.rstrip("s").strip())
        except ValueError:
            raise ValueError(f"{text!r} is not a number of seconds") from None
        if not timing.SHOT_MIN_S <= v <= timing.SHOT_MAX_S:
            raise ValueError(
                f"duration must be between {timing.SHOT_MIN_S} and {timing.SHOT_MAX_S} seconds"
            )
        return v
    if field == "move":
        presets = verified_presets()
        match = next((p for p in presets if p.lower() == text.lower()), None)
        if text.lower() == NO_MOVE:
            return NO_MOVE
        if not match:
            raise ValueError(
                f"{text!r} is not a verified preset; use one of: {', '.join(presets)} or 'no movement'"
            )
        return match
    if field == "brand":
        if text.lower() == "none":
            return {"colors": [], "text": ""}
        colors = [w for w in text.replace(",", " ").split() if w.startswith("#")]
        return {
            "colors": colors,
            "text": " ".join(w for w in text.split() if not w.startswith("#")).strip(" ,"),
        }
    return text


def validate(brief, schema=None):
    """Minimal draft-07 subset: required, enum, type string/number/object, min/max, minLength."""
    schema = schema or json.load(open(SCHEMA, encoding="utf-8"))
    errs = [f"missing {k}" for k in schema["required"] if k not in brief]
    for k, rule in schema["properties"].items():
        if k not in brief:
            continue
        v = brief[k]
        if "enum" in rule and v not in rule["enum"]:
            errs.append(f"{k}={v!r} not in {rule['enum']}")
        t = rule.get("type")
        if t == "string" and (not isinstance(v, str) or len(v) < rule.get("minLength", 0)):
            errs.append(f"{k} must be a string of at least {rule.get('minLength', 0)} characters")
        if t == "number" and not (
            isinstance(v, (int, float))
            and not isinstance(v, bool)
            and rule.get("minimum", v) <= v <= rule.get("maximum", v)
        ):
            errs.append(f"{k} must be a number in [{rule.get('minimum')}, {rule.get('maximum')}]")
        if t == "object" and not isinstance(v, dict):
            errs.append(f"{k} must be an object")
    return errs


def build(answers, ask=None):
    """answers: field -> raw value or None. ask(question, options) is called only for missing fields."""
    brief = {}
    for field, question, default, options in QUESTIONS:
        raw = answers.get(field)
        while True:
            if raw is None and ask is None:
                raw = ""  # automated run: missing means default
            elif raw is None:
                raw = ask(question, options, default)
            try:
                brief[field] = normalize(field, raw, default, options)
                break
            except ValueError as e:
                if ask is None:
                    raise SystemExit(f"--{field.replace('_', '-')}: {e}") from None
                print(f"  {e}")
                raw = None
    brief["archetype"] = ARCHETYPE[brief["purpose"]]
    return brief


def ask_stdin(question, options, default):
    hint = f" [{' / '.join(options)}]" if options else ""
    dflt = f" (default: {default})" if default is not None else ""
    return input(f"{question}{hint}{dflt}\n> ")


def main():
    ap = argparse.ArgumentParser(description="Six-question intake that writes brief.json")
    ap.add_argument("--out", default="brief.json")
    ap.add_argument(
        "--from-flags", action="store_true", help="never prompt; missing answers take defaults"
    )
    for field, _, _, _ in QUESTIONS:
        ap.add_argument(f"--{field.replace('_', '-')}", dest=field)
    a = ap.parse_args()
    answers = {f: getattr(a, f) for f, *_ in QUESTIONS}
    brief = build(answers, None if a.from_flags else ask_stdin)
    errs = validate(brief)
    if errs:
        sys.exit("brief.json is invalid: " + "; ".join(errs))
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(brief, f, indent=2, ensure_ascii=False)
    print(
        f"{brief['subject']} | {brief['purpose']} -> {brief['archetype']} | {brief['move']} | "
        f"{brief['aspect']}, {brief['duration_s']:g} s | keep: {brief['keep']}"
    )
    print(
        f"next: python3 scripts/build_scene.py --archetype {brief['archetype']} --brief {a.out} --out scene.blend"
    )


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
