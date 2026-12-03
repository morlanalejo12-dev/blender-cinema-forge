#!/usr/bin/env python3
"""Sound designed from the motion: the 3D animation drives the mix. Pure Python + ffmpeg.

python3 sound.py --motion anim/normal.motion.json --out anim/normal.wav \
    [--engine engine_loop.wav] [--ambience city.wav] [--video guide.mp4 --mux preview.mp4]

Reads the per-frame data animate.py writes (distance, radial speed, pan, speed, throttle):
  throttle and speed  -> pitch of the engine (or the loop's playback rate)
  radial speed        -> Doppler: c / (c + v), the pitch drops as it passes the lens
  distance            -> level (inverse distance) and air absorption (duller far away)
  pan                 -> equal-power stereo position
  closest approach    -> a whoosh of air when it passes fast and close
Bring real recordings (CC0: BigSoundBank, freesound CC0): --engine is looped and re-pitched,
--ambience is a bed under everything. Without them a synthesized engine (vehicle), prop buzz
(drone) or air (object) stands in: good for timing, replace it for the final mix.
Mastered with ffmpeg loudnorm (two passes) to -14 LUFS integrated, true peak <= -1 dBTP.
"""

from __future__ import annotations

import argparse
import array
import json
import math
import os
import random
import subprocess
import wave

RATE = 48000
C_SOUND = 343.0


RIG_SIZE = {"vehicle": 4.5, "drone": 0.35, "object": 1.0}  # motion.RIGS sizes, in metres


def real_scale(rig: str, size: float | None) -> float:
    """A 1 m model car is animated in body lengths: heard as the real 4.5 m car would sound."""
    if not size:
        return 1.0
    return RIG_SIZE.get(rig, size) / size


def decode(path: str) -> array.array:
    """Any audio file -> mono float samples at RATE (ffmpeg)."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    a = array.array("f")
    a.frombytes(raw)
    if not a:
        raise ValueError(f"{path}: no audio decoded")
    return a


def per_sample(frames: list[dict], key: str, fps: float, n: int) -> array.array:
    """Linear interpolation of a per-frame value onto audio samples."""
    vals = [f[key] for f in frames]
    out = array.array("f", bytes(4 * n))
    spf = RATE / fps
    for i in range(n):
        x = i / spf
        j = min(int(x), len(vals) - 1)
        k = min(j + 1, len(vals) - 1)
        u = x - j
        out[i] = vals[j] * (1 - u) + vals[k] * u
    return out


def doppler(radial: float) -> float:
    """Frequency factor for a source moving away at `radial` m/s (negative = approaching)."""
    return C_SOUND / max(C_SOUND + radial, 1.0)


def gain(distance: float, ref: float) -> float:
    return ref / max(distance, ref)


def air_alpha(distance: float) -> float:
    """One-pole low-pass coefficient: about 16 kHz up close, a few kHz at a hundred metres."""
    cutoff = 16000 / (1 + distance / 25)
    return 1 - math.exp(-2 * math.pi * cutoff / RATE)


def pan_gains(pan: float) -> tuple[float, float]:
    a = (max(-1.0, min(1.0, pan)) + 1) * math.pi / 4
    return math.cos(a), math.sin(a)


def source(rig: str, n: int, speed, throttle, dop, loop: array.array | None, seed: int):
    """The moving source, dry and mono, with Doppler applied to its pitch."""
    out = array.array("f", bytes(4 * n))
    rng = random.Random(seed)
    if loop is not None:
        pos, ln = 0.0, len(loop)
        for i in range(n):
            rate = (0.75 + 0.5 * throttle[i]) * dop[i]
            j = int(pos)
            u = pos - j
            out[i] = loop[j % ln] * (1 - u) + loop[(j + 1) % ln] * u
            pos += rate
        return out
    phase, lp = 0.0, 0.0
    for i in range(n):
        if rig == "drone":
            f0 = (170 + 380 * throttle[i]) * dop[i]
            harm = ((1, 0.6), (2, 0.35), (3, 0.25), (4, 0.12))
            noise_amt = 0.25
        elif rig == "vehicle":
            f0 = (32 + 70 * throttle[i] + 3.2 * speed[i]) * dop[i]
            harm = ((1, 0.7), (2, 0.45), (3, 0.3), (4, 0.18), (6, 0.1))
            noise_amt = 0.2 + 0.02 * speed[i]
        else:
            f0, harm, noise_amt = 0.0, (), 0.15 + 0.15 * speed[i]
        phase += 2 * math.pi * f0 / RATE
        tone = sum(a * math.sin(h * phase + h * 0.7) for h, a in harm)
        lp += 0.08 * (rng.uniform(-1, 1) - lp)  # rumble / air
        out[i] = 0.5 * tone + noise_amt * lp * 3
    return out


def render(motion: dict, seconds: float | None = None, engine: str | None = None,
           ambience: str | None = None, seed: int = 3) -> tuple[array.array, array.array]:  # fmt: skip
    frames, fps = motion["frames"], motion["fps"]
    summary = motion.get("summary", {})
    rig = summary.get("rig", motion.get("rig", "object"))
    k = real_scale(rig, summary.get("size"))
    frames = [{**f, **{key: f[key] * k for key in ("distance", "radial", "speed")}} for f in frames]
    ref = max(RIG_SIZE.get(rig, 1.0), 1.0) * 1.5
    n = int((seconds or len(frames) / fps) * RATE)
    dist = per_sample(frames, "distance", fps, n)
    radial = per_sample(frames, "radial", fps, n)
    pan = per_sample(frames, "pan", fps, n)
    speed = per_sample(frames, "speed", fps, n)
    thr = per_sample(frames, "throttle", fps, n)
    dop = array.array("f", (doppler(r) for r in radial))
    src = source(rig, n, speed, thr, dop, decode(engine) if engine else None, seed)

    left = array.array("f", bytes(4 * n))
    right = array.array("f", bytes(4 * n))
    lp = 0.0
    for i in range(n):
        lp += air_alpha(dist[i]) * (src[i] - lp)
        g = gain(dist[i], ref)
        gl, gr = pan_gains(pan[i])
        left[i], right[i] = lp * g * gl, lp * g * gr

    # whoosh: air pushed past the lens at the closest approach, when it is fast and close
    k = motion.get("closest_frame", 0)
    closest = frames[k]
    strength = min(1.0, closest["speed"] / 15) * gain(closest["distance"], ref)
    if strength > 0.05 and 0 < k < len(frames) - 1:
        rng = random.Random(seed + 1)
        centre, width = k / fps * RATE, 0.25 * RATE
        lo, hi = int(max(0, centre - 3 * width)), int(min(n, centre + 3 * width))
        b = 0.0
        for i in range(lo, hi):
            env = math.exp(-0.5 * ((i - centre) / width) ** 2) * strength * 0.6
            b += 0.25 * (rng.uniform(-1, 1) - b)
            gl, gr = pan_gains(pan[i])
            left[i] += b * env * gl
            right[i] += b * env * gr

    bed = decode(ambience) if ambience else None
    rng = random.Random(seed + 2)
    b = 0.0
    for i in range(n):
        if bed is not None:
            v = bed[i % len(bed)] * 0.18
        else:
            b += 0.02 * (rng.uniform(-1, 1) - b)
            v = b * 0.6
        left[i] += v
        right[i] += v
    return left, right


def write_wav(path: str, left: array.array, right: array.array, peak_db: float = -3.0) -> str:
    peak = max(max(abs(x) for x in left), max(abs(x) for x in right), 1e-9)
    k = 10 ** (peak_db / 20) / peak
    pcm = array.array("h", bytes(2 * 2 * len(left)))
    for i, (a, b) in enumerate(zip(left, right, strict=True)):
        pcm[2 * i] = int(max(-32767, min(32767, a * k * 32767)))
        pcm[2 * i + 1] = int(max(-32767, min(32767, b * k * 32767)))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return path


def loudnorm_json(stderr: str) -> dict:
    j = stderr[stderr.rindex("{") : stderr.rindex("}") + 1]
    return json.loads(j)


def master(raw: str, out: str, lufs: float = -14.0, tp: float = -1.0) -> dict:
    """Two-pass ffmpeg loudnorm; returns the measured output loudness."""
    target = f"I={lufs}:TP={tp}:LRA=11"
    p1 = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            raw,
            "-af",
            f"loudnorm={target}:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    m = loudnorm_json(p1.stderr)
    second = (
        f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
        f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
        f":offset={m['target_offset']}:linear=true:print_format=json"
    )
    p2 = subprocess.run(
        ["ffmpeg", "-hide_banner", "-y", "-i", raw, "-af", second, "-ar", str(RATE), out],
        capture_output=True,
        text=True,
        check=True,
    )
    r = loudnorm_json(p2.stderr)
    return {"lufs": float(r["output_i"]), "true_peak": float(r["output_tp"])}


def mux(video: str, audio: str, out: str) -> str:
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", video, "-i", audio, "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out],
        check=True,
    )  # fmt: skip
    return out


def make(motion_path, out, engine=None, ambience=None, lufs=-14.0, video=None, muxed=None):
    motion = json.load(open(motion_path, encoding="utf-8"))
    left, right = render(motion, engine=engine, ambience=ambience)
    raw = os.path.splitext(out)[0] + ".raw.wav"
    write_wav(raw, left, right)
    stats = master(raw, out, lufs)
    os.remove(raw)
    if video and muxed:
        mux(video, out, muxed)
    return stats


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--motion", required=True, help="<anim>.motion.json from animate.py")
    ap.add_argument("--out", required=True, help=".wav")
    ap.add_argument("--engine", help="a loop of the source (engine, motor, props)")
    ap.add_argument("--ambience", help="a bed (city, wind, forest)")
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--video", help="clip to put the sound on (guide.mp4 or a render)")
    ap.add_argument("--mux", help="output .mp4 with the sound")
    a = ap.parse_args()
    stats = make(a.motion, a.out, a.engine, a.ambience, a.lufs, a.video, a.mux)
    src = "your loop" if a.engine else "synthesized stand-in (replace for the final mix)"
    print(
        f"sound -> {a.out}: {stats['lufs']:.1f} LUFS, true peak {stats['true_peak']:.1f} dBTP, source: {src}"
    )
    if a.mux:
        print(f"preview -> {a.mux}")


if __name__ == "__main__":
    import clierr

    clierr.run(main, __file__)
