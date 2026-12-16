"""Best moments for Shorts, picked for free (no paid AI).

How it works, in two passes so it stays quick on a 1-hour recording:

1. Sound, whole recording (cheap): how loud each second is, and how sudden it is
   (a bang, crash or gunshot jumps far above the last 15 s). Seconds where people
   talk (from the English subtitles) count against a spot: talk usually means a
   cutscene, which is slow and can spoil the story.
2. Picture, only around the best-sounding spots: a small grey copy of the video
   (64x36, 4 frames a second) shows how fast the picture moves (chases, driving,
   fights), hard camera cuts with no bang behind them (cutscene editing), black
   bars at top and bottom (letterboxed cutscene) and black screens (loading).

Each spot gets one score; the best ones that are far apart become Shorts. Each Short
is then tightened to its busiest 25-45 s, starting a few seconds before the peak so
the hook text sits on the build-up. If anything here fails, the caller falls back
to the old "loudest stretch" method.
"""
import json
import os
import subprocess

import numpy as np

from . import config

FPS = 4                 # picture samples per second (pass 2)
W, H = 64, 36           # size of the small grey copy
MIN_LEN, MAX_LEN = 25, config.SHORT_SECONDS
LEAD = 5                # the peak comes at least this many seconds into a Short
CANDIDATE_GAP = 45      # candidates for pass 2 never overlap
WEIGHTS = {"loud": 0.40, "punch": 0.25, "motion": 0.35}
TALK_USELESS = 0.6       # above this share of seconds with words, ignore talk
BARS_PENALTY = 1.5


def _robust_z(x):
    x = np.asarray(x, dtype=np.float32)
    if x.size == 0:
        return x
    med = float(np.median(x))
    mad = float(np.median(np.abs(x - med))) * 1.4826 + 1e-6
    return np.clip((x - med) / mad, -3, 4)


def _smooth(x, n):
    if n <= 1 or x.size == 0:
        return x
    return np.convolve(x, np.ones(n) / n, mode="same")


def sound(path, rate=8000):
    """Per second: loudness (dB) and punch (loudest 50 ms minus the last 15 s)."""
    proc = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar",
                           str(rate), "-f", "s16le", "-"], check=True, capture_output=True)
    s = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32)
    n = len(s) // rate
    if n == 0:
        return np.zeros(0), np.zeros(0)
    frames = s[: n * rate].reshape(n, 20, rate // 20)
    db50 = 20 * np.log10(np.sqrt(np.mean(frames ** 2, axis=2)) + 1e-6)
    loud = 20 * np.log10(np.sqrt(np.mean(frames.reshape(n, -1) ** 2, axis=1)) + 1e-6)
    base = np.array([np.median(loud[max(0, i - 15):i + 1]) for i in range(n)])
    punch = db50.max(axis=1) - base
    return loud, punch


def picture(path, start, length):
    """Per second over [start, start+length): motion, hard cuts, letterbox, dark."""
    proc = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.2f}", "-i", path,
                           "-t", f"{length:.2f}", "-an", "-vf",
                           f"fps={FPS},scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                          check=True, capture_output=True)
    fr = np.frombuffer(proc.stdout, dtype=np.uint8)
    m = fr.size // (W * H)
    n = int(round(length))
    out = {k: np.zeros(n, dtype=np.float32) for k in ("motion", "cut", "bars", "dark")}
    if m < 2:
        return out
    fr = fr[: m * W * H].reshape(m, H, W).astype(np.float32)
    diff = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))           # m-1
    local = np.array([np.median(diff[max(0, i - 8):i + 9]) for i in range(len(diff))])
    is_cut = (diff > 25) & (diff > 3.5 * (local + 1))
    bright = fr.mean(axis=(1, 2))
    # GTA 6 cutscenes are letterboxed with thin bars (~7% of the height, about 2 rows
    # of 36): look at the outermost row at top and bottom only (seen on Part 2, Dec 16)
    top, bottom = fr[:, 0, :].mean(axis=1), fr[:, -1, :].mean(axis=1)
    middle = fr[:, H // 3: 2 * H // 3, :].mean(axis=(1, 2))
    bars = (top < 14) & (bottom < 14) & (middle > 25)
    for sec in range(n):
        a, b = sec * FPS, (sec + 1) * FPS
        if a >= len(diff):
            break
        d = diff[a:b]
        d_clean = d[~is_cut[a:b]] if (~is_cut[a:b]).any() else d
        out["motion"][sec] = float(np.mean(d_clean))
        out["cut"][sec] = float(is_cut[a:b].sum())
        out["bars"][sec] = float(bars[a:b + 1].mean())
        out["dark"][sec] = float((bright[a:b + 1] < 16).mean())
    return out


def _best_cut(s, peak_at):
    """Tighten a window to its busiest 25-45 s, keeping the peak >= LEAD s in."""
    n = len(s)
    if n <= MIN_LEN:
        return 0, n
    c = float(np.percentile(s, 30))
    best, where = None, (0, min(n, MAX_LEN))
    for L in range(MIN_LEN, min(MAX_LEN, n) + 1):
        for a in range(0, n - L + 1):
            if not (a + LEAD <= peak_at < a + L - 3):
                continue
            v = float(np.sum(s[a:a + L] - c))
            if best is None or v > best:
                best, where = v, (a, L)
    return where


def pick(path, count, speech=None, log_path=None, label=""):
    """The `count` best moments, best first: [{start, length, peak, score, why}]."""
    loud, punch = sound(path)
    total = len(loud)
    if total == 0:
        return []
    if total < MIN_LEN + 2:
        return [{"start": 0.0, "length": float(total), "peak": total / 2, "score": 0.0,
                 "why": "short clip, used whole"}]
    talk = np.zeros(total, dtype=np.float32)
    if speech is not None:
        talk[: min(total, len(speech))] = np.asarray(speech[:total], dtype=np.float32)
        if talk.mean() > TALK_USELESS:
            # radio, phone calls and street chatter fill the subtitles too; when nearly
            # every second has words, talk says nothing about cutscenes (Part 2: 98%)
            print(f"  talking in {int(talk.mean() * 100)}% of seconds: not used to find cutscenes")
            talk[:] = 0
    zl, zp = _robust_z(loud), _robust_z(punch)
    zp = np.maximum(zp, 0)                       # only sudden RISES count
    first = WEIGHTS["loud"] * zl + WEIGHTS["punch"] * zp - 1.0 * talk
    win = min(MAX_LEN, total)
    edge = min(config.SKIP_EDGE_SECONDS, total // 10)
    wscore = _smooth(first, win) + 0.5 * _smooth(first, 8)
    # pass 1: candidate windows, by sound only, never overlapping
    k = max(3 * count, 8)
    cands = []
    for centre in np.argsort(wscore)[::-1]:
        centre = int(centre)
        start = max(0, min(centre - win // 2, total - win))
        if start < edge or start + win > total - edge:
            continue
        if all(abs(start - c) >= CANDIDATE_GAP for c in cands):
            cands.append(start)
        if len(cands) >= k:
            break
    if not cands:
        cands = [max(0, (total - win) // 2)]
    # pass 2: picture around each candidate (a little either side, to tighten)
    pad = 10
    pics = {}
    for c in cands:
        a = max(0, c - pad)
        b = min(total, c + win + pad)
        pics[c] = (a, picture(path, a, b - a))
    all_motion = np.concatenate([p["motion"] for _, p in pics.values()])
    med = float(np.median(all_motion)) if all_motion.size else 0.0
    mad = float(np.median(np.abs(all_motion - med))) * 1.4826 + 1e-6 if all_motion.size else 1.0
    results = []
    for c, (a, p) in pics.items():
        n = len(p["motion"])
        sl = slice(a, a + n)
        zm = np.clip((p["motion"] - med) / mad, -3, 4)
        s = (WEIGHTS["loud"] * zl[sl] + WEIGHTS["punch"] * zp[sl] + WEIGHTS["motion"] * zm
             - 1.0 * talk[sl] - 2.0 * p["dark"] - BARS_PENALTY * p["bars"])
        # hard cuts with no bang behind them = cutscene editing
        quiet_cut = p["cut"] * (zp[sl] < 1.0)
        s = s - 0.5 * quiet_cut
        peak_at = int(np.argmax(_smooth(s, 6)))
        off, length = _best_cut(s, peak_at)
        seg = slice(off, off + length)
        score = float(np.mean(s[seg]) + 0.5 * np.max(_smooth(s, 8)[seg]))
        start = a + off
        why = {"loud": round(float(np.mean(zl[sl][seg])), 2),
               "bangs": round(float(np.mean(zp[sl][seg])), 2),
               "motion": round(float(np.mean(zm[seg])), 2),
               "talk": round(float(np.mean(talk[sl][seg])), 2),
               "cutscene_cuts": int(np.sum(quiet_cut[seg])),
               "bars": round(float(np.mean(p["bars"][seg])), 2),
               "dark": round(float(np.mean(p["dark"][seg])), 2)}
        results.append({"start": float(start), "length": float(length),
                        "peak": float(a + peak_at), "score": round(score, 3), "why": why})
    results.sort(key=lambda r: -r["score"])
    chosen = []
    for r in results:
        if all(abs(r["start"] - q["start"]) >= config.PEAK_MIN_GAP_SECONDS for q in chosen):
            chosen.append(r)
        if len(chosen) == count:
            break
    if log_path:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        with open(log_path, "w", encoding="utf-8") as f:
            json.dump({"label": label, "seconds": total, "weights": WEIGHTS,
                       "chosen": chosen, "candidates": results}, f, indent=1)
    for r in chosen:
        print(f"  best moment {_mmss(r['start'])}-{_mmss(r['start'] + r['length'])} "
              f"score {r['score']}: {describe(r)}")
    return chosen


def describe(r):
    w = r["why"]
    parts = []
    if w["loud"] > 0.8:
        parts.append("loud action")
    if w["bangs"] > 0.6:
        parts.append("sudden bangs/crashes")
    if w["motion"] > 0.8:
        parts.append("fast movement")
    if w["talk"] > 0.3:
        parts.append(f"some talking ({int(w['talk'] * 100)}%)")
    if w["cutscene_cuts"] >= 2:
        parts.append(f"{w['cutscene_cuts']} cutscene-style cuts")
    if w["bars"] > 0.3:
        parts.append("cutscene bars")
    return ", ".join(parts) or "best of a quiet stretch"


def _mmss(s):
    s = int(s)
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


def keep_log_dir(limit=30):
    """Score logs are small; keep the newest `limit`."""
    d = config.MOMENTS_DIR
    if not os.path.isdir(d):
        return
    files = sorted((os.path.join(d, f) for f in os.listdir(d)), key=os.path.getmtime)
    for f in files[:-limit]:
        os.remove(f)
