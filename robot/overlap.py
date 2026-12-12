"""Find the minute or two a new recording repeats from the end of the last video.

Ahsan sometimes starts a new recording a little before where the last one ended. We keep
the last TAIL_SECONDS of every full video's sound (state/tails/<key>.wav, 8 kHz mono) and
look for that sound near the start of the next video. The match uses the loudness of 4
frequency bands every 20 ms, so it works across two different recordings of the same
moment (different encoding), but needs the sound to really be the same. If the match is not
clear (or the sound is too quiet to tell), nothing is cut: the video is left whole."""
import os
import subprocess

import numpy as np

from . import config

RATE = 8000
HOP = 160            # 20 ms
WIN = 512
BANDS = [(60, 400), (400, 1000), (1000, 2200), (2200, 3900)]


def _pcm(src, start=None, length=None, from_end=None):
    cmd = ["ffmpeg", "-v", "error"]
    if from_end:
        cmd += ["-sseof", f"-{from_end:.2f}"]
    elif start:
        cmd += ["-ss", f"{start:.2f}"]
    cmd += ["-i", src]
    if length:
        cmd += ["-t", f"{length:.2f}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"]
    out = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(out, dtype=np.int16).astype(np.float32) / 32768


def save_tail(src, out_wav, seconds=None):
    """Keep the last seconds of a video's sound."""
    seconds = seconds or config.TAIL_SECONDS
    os.makedirs(os.path.dirname(out_wav) or ".", exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-sseof", f"-{seconds}", "-i", src, "-vn",
                    "-ac", "1", "-ar", str(RATE), out_wav], check=True)
    return out_wav


def features(samples):
    """Log loudness of 4 bands every 20 ms: shape (frames, 4)."""
    if len(samples) < WIN:
        return np.zeros((0, len(BANDS)), dtype=np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(samples, WIN)[::HOP]
    spec = np.abs(np.fft.rfft(frames * np.hanning(WIN), axis=1)) ** 2
    freqs = np.fft.rfftfreq(WIN, 1 / RATE)
    cols = [spec[:, (freqs >= a) & (freqs < b)].sum(axis=1) for a, b in BANDS]
    return np.log10(np.stack(cols, axis=1) + 1e-7).astype(np.float32)


def _best(query, head):
    """Pearson correlation of query (n, 4) against every position in head; best (pos, r)."""
    n = len(query)
    if len(head) < n:
        return None, 0.0
    q = query - query.mean(axis=0)
    qn = np.sqrt((q ** 2).sum())
    if qn < 1e-3:
        return None, 0.0
    win = np.lib.stride_tricks.sliding_window_view(head, n, axis=0)  # (pos, 4, n)
    win = win - win.mean(axis=2, keepdims=True)
    num = np.einsum("pbn,nb->p", win, q)
    den = np.sqrt((win ** 2).sum(axis=(1, 2))) * qn + 1e-9
    r = num / den
    i = int(np.argmax(r))
    return i, float(r[i])


def find_overlap(tail_wav, video, search_seconds=None):
    """Seconds to cut from the start of video (where the last video ended), or None."""
    search = search_seconds or config.OVERLAP_SEARCH_SECONDS
    tail = features(_pcm(tail_wav))
    head = features(_pcm(video, length=search))
    per_s = RATE / HOP                          # 50 frames a second
    q_len = int(config.OVERLAP_MATCH_SECONDS * per_s)
    if len(tail) < 2 * q_len or len(head) < q_len:
        return None
    # Window 1: the last seconds of the old video. Window 2: the seconds before that.
    p1, r1 = _best(tail[-q_len:], head)
    p2, r2 = _best(tail[-2 * q_len:-q_len], head)
    print(f"  overlap check: match {r1:.2f} at {p1 / per_s if p1 is not None else 0:.1f} s, "
          f"second check {r2:.2f} at {p2 / per_s if p2 is not None else 0:.1f} s")
    if p1 is None or r1 < config.OVERLAP_MIN_MATCH:
        return None
    # Either the second window lines up exactly before the first, or the new recording
    # starts inside the last few seconds (then window 2 is not in it at all).
    lined_up = p2 is not None and r2 >= config.OVERLAP_MIN_MATCH and abs((p1 - p2) - q_len) <= 5
    if not lined_up and p1 > 2:
        return None
    cut = (p1 + q_len) / per_s
    return round(cut, 2) if cut > 1 else None
