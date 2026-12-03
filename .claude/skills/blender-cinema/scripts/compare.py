#!/usr/bin/env python3
"""Compare a final video with the approved shot: what matches, what deviates, what cannot be told.

python3 compare.py --plan packs/S010 --video final.mp4 --out report
python3 compare.py --plan packs/sequence.json --video final.mp4 --approved previz.mp4 --out report
python3 compare.py --plan packs/S010 --video final.mp4 --annotations points.json --out report

Everything is measured on the pixels and timestamps of --video. Output: report.json (for other
programs), report.html and comparison.png (for people). Frames are zero-based.

How the subject is found, per frame:
  annotations   a person's mark on the final video: {"points": [{"frame": 12, "x": 0.5, "y": 0.4,
                "visible": true, "track": true}]}; x and y are fractions of the frame. "track": true
                also follows that patch of the final video to the other frames of the same shot.
  approved      the patch of the approved video at the planned point, searched in the whole final
                frame. Works only if both videos look alike there; otherwise the answer is
                "indeterminate" and the report asks for a mark.

Exit code: 0 all match, 3 something deviates, 4 something needs a person, 1 or 2 bad input.
A displacement on screen does not prove which 3D path the camera took.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import manifest  # noqa: E402
import timing  # noqa: E402
import videoio  # noqa: E402

PASS, DEVIATES, REVIEW = "pass", "deviates", "indeterminate"
LABEL = {PASS: "cumple", DEVIATES: "se desvía", REVIEW: "indeterminado"}
EXIT = {PASS: 0, DEVIATES: 3, REVIEW: 4}
GRID_W = 192  # pixels of the measuring grid; one step is 0.52 % of the width
CUT_MIN = 10.0  # mean grey levels (0-255) that change at a cut
CUT_RATIO = 4.0  # and at least this many times the usual change around it
CUT_WINDOW_S = 1.0  # a cut further than this from the plan is not taken for the planned one
MIN_SCORE = 0.80  # normalised correlation below this: the subject was not recognised
MIN_LEAD = 0.06  # the best place must beat any other place by this much
MIN_CONTRAST = 6.0  # grey-level deviation inside the patch; a flat patch cannot be found
PAD = 1.25  # the patch is this much larger than the subject box
COARSE = 24  # long side of the patch, pixels, when the whole frame is searched
SAMPLES = 5  # frames measured per shot
ASPECT_TOL = 0.01
LIMITS = (
    "El desplazamiento se mide en la pantalla. Por sí solo no dice qué recorrido 3D hizo la cámara.",
    "Un corte solo se reconoce si es limpio: los fundidos y los cortes entre imágenes casi iguales "
    "quedan indeterminados.",
)


# ---------------------------------------------------------------- pixels


def change(a, b, step=3):
    n = len(a[::step])
    return sum(abs(x - y) for x, y in zip(a[::step], b[::step], strict=True)) / n


def find_cuts(frames):
    """Indices of the first frame after each clean cut."""
    d = [0.0] + [change(a, b) for a, b in zip(frames, frames[1:], strict=False)]
    cuts = []
    for i in range(1, len(d)):
        around = sorted(d[j] for j in range(max(1, i - 6), min(len(d), i + 7)) if j != i)
        usual = around[len(around) // 2] if around else 0.0
        if d[i] < CUT_MIN or d[i] < CUT_RATIO * usual:
            continue
        # a flash comes back to the earlier image; a cut does not
        later = [change(frames[i - 1], frames[j]) for j in range(i + 1, min(i + 4, len(d)))]
        came_from = [change(frames[j], frames[i]) for j in range(max(0, i - 4), i - 1)]
        if min(later + came_from, default=d[i]) > 0.4 * d[i]:
            cuts.append(i)
    return cuts


def half(img, w, h):
    hw, hh, out = w // 2, h // 2, bytearray()
    for y in range(hh):
        a, b = img[2 * y * w : (2 * y + 1) * w], img[(2 * y + 1) * w : (2 * y + 2) * w]
        out += bytes((a[2 * x] + a[2 * x + 1] + b[2 * x] + b[2 * x + 1]) // 4 for x in range(hw))
    return bytes(out), hw, hh


def crop(img, w, x0, y0, pw, ph):
    return b"".join(img[(y0 + r) * w + x0 : (y0 + r) * w + x0 + pw] for r in range(ph))


def stats(p):
    m = sum(p) / len(p)
    return m, math.sqrt(sum((v - m) ** 2 for v in p) / len(p))


def ncc(patch, pm, ps, win):
    m, s = stats(win)
    if s < 1e-6:
        return 0.0
    return sum((a - pm) * (b - m) for a, b in zip(patch, win, strict=True)) / (len(patch) * ps * s)


def locate(patch, pw, ph, img, w, h):
    """Best place of the patch in the image: (x, y of its top left corner, score, lead), or None
    when the patch is flat. The whole image is searched at the smallest size, then the best place
    is refined at each larger size."""
    levels = [(patch, pw, ph, img, w, h)]
    while len(levels) < 2 or max(levels[-1][1:3]) > COARSE:
        a, aw, ah, b, bw, bh = levels[-1]
        if min(aw, ah) < 8:
            break
        levels.append((*half(a, aw, ah), *half(b, bw, bh)))
    found = []
    for n, (a, aw, ah, b, bw, bh) in enumerate(reversed(levels)):
        m, s = stats(a)
        if s < (MIN_CONTRAST if n == len(levels) - 1 else MIN_CONTRAST / 2):
            return None
        xs, ys = range(bw - aw + 1), range(bh - ah + 1)
        if found:
            xs = range(max(0, 2 * found[0] - 2), min(bw - aw, 2 * found[0] + 3) + 1)
            ys = range(max(0, 2 * found[1] - 2), min(bh - ah, 2 * found[1] + 3) + 1)
        scores = {(x, y): ncc(a, m, s, crop(b, bw, x, y, aw, ah)) for y in ys for x in xs}
        if not scores:
            return None
        (x, y), top = max(scores.items(), key=lambda kv: kv[1])
        if not found:
            far = [
                v for (i, j), v in scores.items() if abs(i - x) > aw // 2 or abs(j - y) > ah // 2
            ]
            lead = top - max(far, default=0.0)
        found = [x, y, top]
    return *found, lead


def patch_at(img, w, h, x, y, bw, bh):
    """Patch of the subject box plus a margin, so a plain subject keeps its outline, clipped to the
    frame: (patch, pw, ph, its x and y, offset of the point inside it), or None if too little of it
    is inside."""
    pw, ph = max(14, round(bw * PAD * w)), max(14, round(bh * PAD * h))
    cx, cy = x * w, y * h
    x0, y0 = max(0, round(cx - pw / 2)), max(0, round(cy - ph / 2))
    x1, y1 = min(w, round(cx + pw / 2)), min(h, round(cy + ph / 2))
    pw, ph = x1 - x0, y1 - y0
    if pw < 10 or ph < 10:
        return None
    # room to slide: a patch as wide as the frame would be found in one place only
    pw, ph = min(pw, round(w * 0.8)), min(ph, round(h * 0.8))
    x0 = min(x0, w - pw) if x1 < w else w - pw
    y0 = min(y0, h - ph) if y1 < h else h - ph
    pw, ph = pw // 2 * 2, ph // 2 * 2
    return crop(img, w, x0, y0, pw, ph), pw, ph, (x0, y0), (cx - x0, cy - y0)


def search(source, where, box, target, w, h):
    """Look for the point of source in target. Returns ((x, y, score), None) or (None, reason)."""
    got = patch_at(source, w, h, *where, *box)
    if not got:
        return None, "el punto previsto queda casi fuera del cuadro"
    patch, pw, ph, (x0, y0), (ox, oy) = got
    hit = locate(patch, pw, ph, target, w, h)
    if hit is None:
        return None, "la zona no tiene rasgos suficientes para seguirla"
    x, y, score, lead = hit
    if lead < MIN_LEAD and score > MIN_SCORE / 2:
        return (
            None,
            f"hay varios lugares igual de parecidos (ventaja {lead:.2f}, mínima {MIN_LEAD:.2f})",
        )
    if score < MIN_SCORE:
        return None, f"el sujeto no se reconoce (parecido {score:.2f}, mínimo {MIN_SCORE:.2f})"
    if (x != x0 and x in (0, w - pw)) or (y != y0 and y in (0, h - ph)):
        return None, "el sujeto llega al borde del cuadro: puede seguir afuera"
    return ((x + ox) / w, (y + oy) / h, score), None


# ---------------------------------------------------------------- checks


def check(id_, label, status, expected, observed, unit, tolerance, frames=(), note="", **extra):
    return {
        "id": id_, "label": label, "status": status, "expected": expected, "observed": observed,
        "unit": unit, "tolerance": tolerance, "frames": list(frames), "note": note, **extra,
    }  # fmt: skip


def check_format(plan, v):
    t, scene = plan["timing"], plan.get("scene") or {}
    out, missing = [], "el plan no trae este dato"
    if t["fps"] is None:
        out.append(
            check("fps", "Cuadros por segundo", REVIEW, None, v["fps"], "fps", 0.01, note=missing)
        )
    else:
        same = abs(float(timing.parse_fps(t["fps"])) - float(timing.parse_fps(v["fps"]))) < 0.01
        note = "" if v["constant_rate"] else "el video no tiene un ritmo de cuadros constante"
        state = DEVIATES if not same else (REVIEW if note else PASS)
        out.append(
            check("fps", "Cuadros por segundo", state, t["fps"], v["fps"], "fps", 0.01, note=note)
        )
    n = t["frame_count"]
    state = REVIEW if n is None else (PASS if abs(v["frames"] - n) <= 1 else DEVIATES)
    out.append(
        check("frames", "Cantidad de cuadros", state, n, v["frames"], "cuadros", 1,
              note=missing if n is None else "")
    )  # fmt: skip
    res, seen = scene.get("resolution"), round(v["width"] / v["height"], 4)
    if not res:
        return out + [
            check("aspect", "Proporción del cuadro", REVIEW, None, seen, "ancho/alto", ASPECT_TOL,
                  note=missing)
        ]  # fmt: skip
    want = round(res[0] / res[1], 4)
    state = PASS if abs(seen / want - 1) <= ASPECT_TOL else DEVIATES
    note = f"plan {res[0]}x{res[1]}, video {v['width']}x{v['height']}"
    return out + [
        check(
            "aspect",
            "Proporción del cuadro",
            state,
            want,
            seen,
            "ancho/alto",
            ASPECT_TOL,
            note=note,
        )
    ]


def plan_index(v, fps):
    """Plan frame number of every frame of the video, by its timestamp."""
    return [round(t * float(fps)) for t in v["times"]]


def match_cuts(planned, seen, window):
    """Pair each planned cut with the closest free seen cut inside the window."""
    pairs, free = {}, list(seen)
    for c in planned:
        near = min(free, key=lambda s: abs(s - c), default=None)
        if near is not None and abs(near - c) <= window:
            pairs[c] = near
            free.remove(near)
    return pairs, free


def check_cuts(plan, seen, fps):
    ap, out = plan["approved"], []
    tol = ap.get("cut_tolerance_frames", manifest.CUT_TOL)
    pairs, extra = match_cuts(ap["cuts"], seen, CUT_WINDOW_S * float(fps))
    for i, c in enumerate(ap["cuts"], 1):
        if c not in pairs:
            note = "no se ve un corte limpio cerca: revisalo a ojo"
            out.append(check(f"cut_{i}", f"Corte {i}", REVIEW, c, None, "cuadro", tol, [c], note))
            continue
        got, delta = pairs[c], pairs[c] - c
        state = PASS if abs(delta) <= tol else DEVIATES
        note = "" if not delta else f"{abs(delta)} cuadro(s) {'tarde' if delta > 0 else 'antes'}"
        out.append(
            check(f"cut_{i}", f"Corte {i}", state, c, got, "cuadro", tol, sorted({c, got}), note,
                  delta=delta)
        )  # fmt: skip
    state = DEVIATES if extra else PASS
    note = f"en los cuadros {extra}" if extra else ""
    out.append(
        check("extra_cuts", "Cortes no previstos", state, 0, len(extra), "cortes", 0, extra, note)
    )
    return out, pairs


def usable_spans(plan, pairs):
    """Per shot, the frames that belong to it both in the plan and in the video."""
    n, cuts = plan["timing"]["frame_count"], plan["approved"]["cuts"]
    edges = [0, *cuts, n]
    return [
        (a, b, max(a, pairs.get(a, a)), min(b, pairs.get(b, b)))
        for a, b in zip(edges, edges[1:], strict=False)
    ]


def pick(frames, k=SAMPLES):
    if len(frames) <= k:
        return frames
    return sorted({frames[round(i * (len(frames) - 1) / (k - 1))] for i in range(k)})


def first_index(v, fps):
    by_plan = {}
    for i, f in enumerate(plan_index(v, fps)):
        by_plan.setdefault(f, i)
    return by_plan


def measure(plan, v, final, approved, marks, w, h, pairs):
    """Where the subject is in the sampled frames."""
    by_plan = first_index(v, timing.parse_fps(plan["timing"]["fps"]))
    track = {p["frame"]: p for p in plan["approved"]["framing"]["track"]}
    rows = []
    for a, b, lo, hi in usable_spans(plan, pairs):
        have = [f for f in sorted(track) if lo <= f < hi and f in by_plan]
        own = {f: m for f, m in marks.items() if lo <= f < hi and f in by_plan}
        anchor = next(
            (f for f, m in own.items() if m.get("track") and m.get("visible", True)), None
        )
        chosen = sorted(set(pick(have)) | (set(own) & set(track)))
        if not chosen and any(a <= f < b for f in track):
            rows.append({"frame": a, "reason": "ningún cuadro de esta toma coincide en el tiempo"})
        for f in chosen:
            p = track[f]
            row = {"frame": f, "expected": [p["x"], p["y"]]}
            rows.append(row)
            if not p.get("inside", True):
                row["skipped"] = "fuera del cuadro a propósito"
                continue
            img, box = final[by_plan[f]], (p.get("w", 0.12), p.get("h", 0.12))
            if f in own:
                if own[f].get("visible", True):
                    row |= {"observed": [own[f]["x"], own[f]["y"]], "how": "marca manual"}
                else:
                    row["reason"] = "marcado a mano como no visible"
                continue
            if anchor is not None:
                src, at = final[by_plan[anchor]], (own[anchor]["x"], own[anchor]["y"])
                hit, why = search(src, at, box, img, w, h)
                how = "seguido desde una marca"
            elif approved is not None and f < len(approved):
                hit, why = search(approved[f], (p["x"], p["y"]), box, img, w, h)
                how = "comparado con el video aprobado"
            else:
                hit, why, how = None, "falta el video aprobado o una marca manual", None
            if hit:
                row |= {"observed": [round(hit[0], 5), round(hit[1], 5)], "score": round(hit[2], 3)}
                row["how"] = how
            else:
                row["reason"] = why
    for r in rows:
        if "observed" in r:
            dx = (r["observed"][0] - r["expected"][0]) * 100
            dy = (r["observed"][1] - r["expected"][1]) * 100 * h / w
            r["dx_pct_width"], r["dy_pct_width"] = round(dx, 2), round(dy, 2)
            r["displacement_pct_width"] = round(math.hypot(dx, dy), 2)
    return rows


def check_framing(plan, rows, aspect_ok):
    tol = plan["approved"]["framing"]["tolerance_pct_width"]

    def result(state, seen, frames, note):
        return check(
            "framing", "Encuadre del sujeto", state, 0, seen, "% del ancho", tol, frames, note,
            samples=rows,
        )  # fmt: skip

    if not aspect_ok:
        return result(
            REVIEW, None, [], "la proporción no coincide: no se sabe qué parte se recortó"
        )
    if not rows:
        return result(REVIEW, None, [], "el plan no trae la posición del sujeto")
    got = [r for r in rows if "observed" in r]
    lost = [r for r in rows if "reason" in r]
    if not got:
        why = lost[0]["reason"] if lost else "el sujeto está fuera del cuadro en todo el plan"
        return result(REVIEW, None, [r["frame"] for r in lost], why)
    worst = max(got, key=lambda r: r["displacement_pct_width"])
    if worst["displacement_pct_width"] > tol:
        note = f"peor cuadro {worst['frame']}: {worst['dx_pct_width']:+.1f} % horizontal, "
        note += f"{worst['dy_pct_width']:+.1f} % vertical"
        if lost:
            note += f"; sin medir en {[r['frame'] for r in lost]}"
        bad = [r["frame"] for r in got if r["displacement_pct_width"] > tol]
        return result(DEVIATES, worst["displacement_pct_width"], bad, note)
    if lost:
        at = [r["frame"] for r in lost]
        return result(
            REVIEW, None, at, f"no se puede medir en los cuadros {at}: {lost[0]['reason']}"
        )
    return result(PASS, worst["displacement_pct_width"], [worst["frame"]], "")


# ---------------------------------------------------------------- pictures and report


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def cross(x, y, w, h, colour):
    cx, cy, r = round(x * w), round(y * h), 12
    return (
        f"drawbox=x={cx - r}:y={cy - 1}:w={2 * r}:h=3:color={colour}:t=fill,"
        f"drawbox=x={cx - 1}:y={cy - r}:w=3:h={2 * r}:color={colour}:t=fill"
    )


def still_of(video, index, w, h, marks, out):
    crosses = [cross(x, y, w, h, c) for x, y, c in marks]
    if video is None:
        src = ["-f", "lavfi", "-i", f"color=0x303030:s={w}x{h}"]
        vf = crosses or ["null"]
    else:
        src = ["-i", os.path.abspath(video)]
        vf = [f"select=eq(n\\,{index})", f"scale={w}:{h},setsar=1", *crosses]
    ffmpeg(*src, "-vf", ",".join(vf), "-fps_mode", "passthrough", "-frames:v", 1, out)


def relevant(checks, rows):
    """Frames worth seeing, with the reason, at most eight."""
    out = {}
    for r in [x for x in rows if "reason" in x][:1]:
        out[r["frame"]] = "no se puede medir el sujeto"
    got = [x for x in rows if "observed" in x]
    if got:
        worst = max(got, key=lambda x: x["displacement_pct_width"])
        out.setdefault(worst["frame"], "mayor desplazamiento del sujeto")
    for c in checks:
        if c["id"].startswith("cut_"):
            e, o = c["expected"], c["observed"]
            out.setdefault(e - 1, "último cuadro antes del corte previsto")
            out.setdefault(e, "corte previsto")
            if o is not None and o != e:
                out.setdefault(o - 1, "último cuadro antes del corte observado")
                out.setdefault(o, "corte observado")
    return dict(sorted(list(out.items())[:8]))


def pictures(out, video, v, approved, n_approved, fps, frames, rows, track):
    """comparison.png: approved on top, final below, one column per frame."""
    w = 320
    h = round(w * v["height"] / v["width"] / 2) * 2
    by_plan = first_index(v, fps)
    seen = {r["frame"]: r for r in rows}
    tmp = tempfile.mkdtemp(dir=out)
    try:
        cols, shown = [], []
        for f in frames:
            if f not in by_plan:
                continue
            p = track.get(f)
            plan_mark = [(p["x"], p["y"], "lime")] if p and p.get("inside", True) else []
            got = seen.get(f, {}).get("observed")
            marks = plan_mark + ([(*got, "red")] if got else [])
            a, b = os.path.join(tmp, f"a{f}.png"), os.path.join(tmp, f"b{f}.png")
            has = approved if approved and f < n_approved else None
            still_of(has, f, w, h, plan_mark, a)
            still_of(video, by_plan[f], w, h, marks, b)
            cols.append((a, b))
            shown.append(f)
        if not cols:
            return None, []
        inputs = [x for pair in cols for p in pair for x in ("-i", p)]
        n = len(cols)
        fc = "".join(
            f"[{2 * i}]format=rgb24,pad=iw:ih+6:0:0:white[a{i}];[{2 * i + 1}]format=rgb24[b{i}];"
            f"[a{i}][b{i}]vstack,pad=iw+8:ih:4:0:white[c{i}];"
            for i in range(n)
        )
        fc += "".join(f"[c{i}]" for i in range(n)) + (f"hstack={n}" if n > 1 else "null")
        ffmpeg(*inputs, "-filter_complex", fc, "-frames:v", 1, os.path.join(out, "comparison.png"))
        return "comparison.png", shown
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def show(x):
    return "—" if x is None else str(x)


def write_html(out, rep, reasons):
    e = html.escape
    rows = "".join(
        f"<tr class='{c['status']}'><td>{e(c['label'])}</td><td><b>{LABEL[c['status']]}</b></td>"
        f"<td>{e(show(c['expected']))}</td><td>{e(show(c['observed']))}</td><td>{e(c['unit'])}</td>"
        f"<td>±{e(show(c['tolerance']))}</td><td>{e(', '.join(map(str, c['frames'])))}</td>"
        f"<td>{e(c['note'])}</td></tr>"
        for c in rep["checks"]
    )
    pic = ""
    if rep["comparison"]:
        caps = "".join(f"<li>Cuadro {f}: {e(reasons[f])}</li>" for f in rep["comparison_frames"])
        pic = (
            "<h2>Imágenes</h2><p>Arriba el plano aprobado, abajo el video final. "
            "Cruz verde: dónde debía estar el sujeto. Cruz roja: dónde se lo midió. "
            "Si falta el video aprobado, arriba queda gris.</p>"
            f"<img src='{rep['comparison']}' alt='Plano aprobado y video final, cuadro por cuadro' "
            f"style='max-width:100%'><p>De izquierda a derecha:</p><ol>{caps}</ol>"
        )
    old = "".join(f"<li>{e(x)}</li>" for x in rep["plan"]["cannot_provide"])
    old = f"<h2>Lo que este plan no trae</h2><ul>{old}</ul>" if old else ""
    doc = f"""<!doctype html><html lang="es"><meta charset="utf-8"><title>Informe de plano</title>
<style>body{{font:16px/1.5 sans-serif;max-width:1100px;margin:2em auto;padding:0 1em;color:#111;background:#fff}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #bbb;padding:.4em;text-align:left;vertical-align:top}}
.pass b{{color:#16602a}}.deviates b{{color:#a11212}}.indeterminate b{{color:#8a5a00}}</style>
<h1>Resultado: {LABEL[rep["overall"]]}</h1>
<p>Plano: {e(str(rep["plan"]["shot_id"]))}. Video: {e(rep["video"]["file"])}.
Los cuadros se numeran desde cero.</p>
<table><tr><th>Qué se revisó</th><th>Estado</th><th>Esperado</th><th>Observado</th><th>Unidad</th>
<th>Tolerancia</th><th>Cuadros</th><th>Nota</th></tr>{rows}</table>{pic}{old}
<h2>Límites</h2><ul>{"".join(f"<li>{e(x)}</li>" for x in rep["limits"])}</ul></html>
"""
    tmp = os.path.join(out, "report.html.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(doc)
    os.replace(tmp, os.path.join(out, "report.html"))


def load_marks(path, n):
    if not path:
        return {}
    data = json.load(open(path, encoding="utf-8"))
    points = data.get("points") if isinstance(data, dict) else None
    if not isinstance(points, list) or not points:
        raise SystemExit("annotations: no points; see compare.py --help for the format")
    marks = {}
    for m in points:
        f = m.get("frame") if isinstance(m, dict) else None
        if isinstance(f, bool) or not isinstance(f, int) or not 0 <= f < n:
            raise SystemExit(f"annotations: frame {f!r} is not a plan frame (0 to {n - 1})")
        if m.get("visible", True):
            for k in ("x", "y"):
                if not 0 <= timing.number(m.get(k), f"annotations: frame {f} {k}") <= 1:
                    raise SystemExit(f"annotations: frame {f} {k} must be between 0 and 1")
        marks[f] = m
    return marks


def default_approved(plan, plan_path, out):
    """The guide clip of the pack, or the guides of the sequence joined, if they exist."""
    root = plan_path if os.path.isdir(plan_path) else os.path.dirname(os.path.abspath(plan_path))
    clips = [os.path.join(root, r) for r in plan["references"] if r.endswith("guide.mp4")]
    clips = [c for c in clips if os.path.exists(c)]
    if not clips or len(clips) != len(plan["declared"].get("shots", [1])):
        return None
    if len(clips) == 1:
        return clips[0]
    joined = os.path.join(out, "approved.mp4")
    inputs = [x for c in clips for x in ("-i", c)]
    fc = "".join(f"[{i}:v]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=1"
    ffmpeg(
        *inputs, "-filter_complex", fc, "-c:v", "libx264", "-crf", 16, "-pix_fmt", "yuv420p", joined
    )
    return joined


def run(plan_path, video, out, approved=None, annotations=None):
    """Compare and write the report into out. Returns the report as a dict."""
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise SystemExit(f"{tool} is not on PATH; run doctor.py for the install command")
    plan, v = manifest.read(plan_path), videoio.probe(video)
    inside = [os.path.abspath(os.path.join(out, n)) for n in ("approved.mp4", "comparison.png")]
    if os.path.abspath(video) in inside:
        raise SystemExit("--video would be overwritten by the report; use another --out")
    os.makedirs(out, exist_ok=True)
    checks = check_format(plan, v)
    aspect_ok = all(c["status"] == PASS for c in checks if c["id"] == "aspect")
    reasons, pic, shown = {}, None, []
    approved = approved or default_approved(plan, plan_path, out)
    if plan["timing"]["fps"] and plan["timing"]["frame_count"]:
        fps = timing.parse_fps(plan["timing"]["fps"])
        w, h = GRID_W, round(GRID_W * v["height"] / v["width"] / 2) * 2
        final, ref, rows = videoio.grey(video, w, h), None, []
        if len(final) != v["frames"]:
            raise SystemExit(f"{video}: {v['frames']} timestamps but {len(final)} frames decoded")
        if approved:
            if videoio.probe(approved)["frames"] != plan["timing"]["frame_count"]:
                print("AVISO: el video aprobado no tiene los cuadros del plan; no se usa")
                approved = None
            else:
                ref = videoio.grey(approved, w, h)
        marks = load_marks(annotations, plan["timing"]["frame_count"])
        index = plan_index(v, fps)
        cut_checks, pairs = check_cuts(plan, [index[i] for i in find_cuts(final)], fps)
        checks += cut_checks
        if aspect_ok:
            rows = measure(plan, v, final, ref, marks, w, h, pairs)
        checks.append(check_framing(plan, rows, aspect_ok))
        reasons = relevant(checks, rows)
        track = {p["frame"]: p for p in plan["approved"]["framing"]["track"]}
        pic, shown = pictures(out, video, v, approved, len(ref or []), fps, reasons, rows, track)
    else:
        note = "; ".join(plan.get("cannot_provide", [])) or "el plan no trae fps ni cuadros"
        checks.append(
            check(
                "framing", "Encuadre del sujeto", REVIEW, None, None, "% del ancho", None, note=note
            )
        )
    states = {c["status"] for c in checks}
    rep = {
        "schema": "bcf.report/1",
        "overall": DEVIATES if DEVIATES in states else (REVIEW if REVIEW in states else PASS),
        "plan": {
            "shot_id": plan["shot_id"],
            "run_id": plan["run_id"],
            "legacy": plan.get("legacy", False),
            "cannot_provide": plan.get("cannot_provide", []),
        },
        "video": {
            "file": os.path.basename(video),
            "sha256": manifest.sha256(video),
            **{k: v[k] for k in ("width", "height", "fps", "frames", "constant_rate", "codec")},
        },
        "approved_video": approved and os.path.basename(approved),
        "frame_convention": manifest.CONVENTION,
        "checks": checks,
        "comparison": pic,
        "comparison_frames": shown,
        "limits": list(LIMITS),
        "tools": manifest.tool_versions(),
    }
    write_html(out, rep, reasons)
    manifest.write_json(os.path.join(out, "report.json"), rep)
    return rep


def summary(rep):
    lines = [f"Resultado: {LABEL[rep['overall']]}"]
    for c in rep["checks"]:
        lines.append(
            f"  {LABEL[c['status']]:13} {c['label']}: esperado {show(c['expected'])}, observado "
            f"{show(c['observed'])} {c['unit']} (tolerancia {show(c['tolerance'])})"
            + (f". {c['note']}" if c["note"] else "")
        )
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog=__doc__.split("\n", 2)[2],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--plan", required=True, help="pack folder, shot.json or sequence.json")
    ap.add_argument("--video", required=True, help="the final video, a local file")
    ap.add_argument("--approved", help="approved video; default the guide clip(s) of the plan")
    ap.add_argument("--annotations", help="marks made by a person on the final video (JSON)")
    ap.add_argument("--out", required=True, help="folder for the report")
    a = ap.parse_args()
    rep = run(a.plan, a.video, a.out, a.approved, a.annotations)
    print(summary(rep))
    print(f"Informe: {os.path.abspath(os.path.join(a.out, 'report.html'))}")
    return EXIT[rep["overall"]]


if __name__ == "__main__":
    import clierr

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(clierr.run(main, __file__))
