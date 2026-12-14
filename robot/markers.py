"""Read the screen with OCR (tesseract): mission names, chapter cards, the pause menu, and\nany 'MISSION PASSED' type screen (GTA 6 seems to show none)."""
import glob
import os
import re
import shutil
import subprocess
import tempfile

from . import config, media


def _norm(text):
    text = text.upper().translate(str.maketrans({"1": "I", "|": "I", "!": "I", "0": "O", "5": "S"}))
    return re.sub(r"[^A-Z ]+", " ", text).split()


def _hit(text):
    words = " ".join(_norm(text))
    for phrase in config.MISSION_END_WORDS:
        if phrase in words:
            return True
    # OCR often drops or garbles one word; "PASSED" next to anything like MISSION counts.
    if re.search(r"\bM[IL]SS[IL]ON\b.{0,3}\b(PASSED|COMPLETED?)\b", words):
        return True
    # A big result screen has little other text; the word may sit alone.
    tokens = [t for t in words.split() if len(t) > 2]
    return len(tokens) <= 6 and any(t in ("PASSED", "COMPLETE", "COMPLETED") for t in tokens)


def _is_menu(text):
    words = " ".join(_norm(text))
    return sum(1 for w in config.PAUSE_MENU_WORDS if w in words) >= config.PAUSE_MENU_MIN_HITS


def mission_ends(path, start=0.0):
    """Seconds (from the file's start) where an end-of-mission screen appears, after `start`."""
    hits = _scan(path, start, config.OCR_EVERY_SECONDS, crop="crop=iw*0.8:ih*0.45:iw*0.1:ih*0.2,")
    return _merge_runs([t for t, kind in hits if kind == "end"])


def _pink(path, start=0.0):
    """Per second from `start`: pink pixels mid-screen and in the bottom-right corner (160x90)."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.2f}", "-i", path, "-vf",
                          "fps=1,scale=160:90", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    fr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 90, 160, 3).astype(np.int16)
    pink = (fr[..., 0] > 190) & (fr[..., 2] > 120) & (fr[..., 0] - fr[..., 1] > 70)
    return pink[:, 25:65, 16:144].sum(axis=(1, 2)), pink[:, 80:90, 110:160].sum(axis=(1, 2))


def _mission_names():
    import json
    try:
        with open(config.MISSIONS_FILE, encoding="utf-8") as f:
            chapters = json.load(f)["chapters"]
    except (OSError, ValueError, KeyError):
        return []
    return [(int(c), n) for c, ch in chapters.items() for n in ch["missions"] if int(c) > 0]


def _match_name(text):
    """The mission from the list that the corner text spells, or None.

    The name is in capitals; subtitles near it are not, so capitals alone are tried too."""
    import difflib
    tries = []
    for line in text.splitlines():
        tries.append(line)
        tries.append(" ".join(w for w in line.split() if w.isupper()))
    best, score = None, 0.0
    for t in tries:
        clean = re.sub(r"[^A-Z ]+", "", t.upper()).strip()
        if len(clean) < 3:
            continue
        for chapter, name in _mission_names():
            r = difflib.SequenceMatcher(None, clean, re.sub(r"[^A-Z ]+", "", name.upper())).ratio()
            if r > score:
                best, score = (chapter, name), r
    return best if score >= 0.75 else None


def _read_corner(path, t):
    tmp = tempfile.mkdtemp(prefix="corner")
    try:
        img = os.path.join(tmp, "c.png")
        media.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
                   "-vf", "crop=iw*0.35:ih*0.12:iw*0.65:ih*0.88,scale=iw*3:-2,format=gray", img])
        return subprocess.run(["tesseract", img, "stdout", "--psm", "11", "-l", "eng"],
                              capture_output=True, text=True).stdout
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def picture_cut(path, lo, hi):
    """The sharpest change of picture between lo and hi seconds: a scene cut."""
    import numpy as np
    lo = max(lo, 0.0)
    fps = 5
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{lo:.2f}", "-i", path, "-t",
                          f"{max(hi - lo, 0.4):.2f}", "-vf", f"fps={fps},scale=64:36,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    frames = np.frombuffer(out, dtype=np.uint8).reshape(-1, 36, 64).astype(np.float32)
    if len(frames) < 2:
        return hi
    change = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    return round(lo + (int(np.argmax(change)) + 1) / fps, 2)


def sound_rise(path, lo, hi):
    """Where the sound gets much louder between lo and hi: a chapter's song kicking in after
    the quiet talk of the last cutscene. Snapped to the nearest scene cut within a second."""
    import numpy as np
    lo = max(lo, 0.0)
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{lo:.2f}", "-i", path, "-t",
                          f"{hi - lo:.2f}", "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
    step = 800                                   # 0.1 s
    n = len(x) // step
    if n < 30:
        return hi
    rms = np.sqrt((x[: n * step].reshape(n, step) ** 2).mean(axis=1)) + 1e-4
    db = 20 * np.log10(rms)
    w = 15                                       # 1.5 s before vs after
    rise = [db[i:i + w].mean() - db[i - w:i].mean() for i in range(w, n - w)]
    t = lo + (w + int(np.argmax(rise))) * 0.1
    near = picture_cut(path, t - 1.0, t + 1.0)
    print(f"  sound rises most at {t:.1f} s (+{max(rise):.0f} dB); scene cut at {near:.1f} s")
    return near


def screen_marks(path, start=0.0):
    """What the game writes on screen: chapter cards [t] and mission names [(t, chapter, name)]."""
    if not shutil.which("tesseract"):
        return [], []
    mid, corner = _pink(path, start)
    cards = []
    for i, v in enumerate(mid):
        if v >= config.CHAPTER_CARD_PINK and not (cards and start + i - cards[-1] <= 60):
            cards.append(start + i)
    names, last = [], -999
    for i, v in enumerate(corner):
        t = start + i
        if v < config.TITLE_CORNER_PINK or t - last < 20:
            continue
        hit = _match_name(_read_corner(path, t + 0.5))
        if hit:
            names.append((t, hit[0], hit[1]))
            last = t
    return cards, names


def mission_starts(path, start=0.0):
    """[{"cut", "seen", "chapter", "name"}]: where each mission that starts in this file begins.

    "seen" is when its name shows; "cut" is where its opening starts: for a chapter's first
    mission, just before the chapter card's opening scenes; otherwise the scene cut in the
    half minute before the name."""
    cards, names = screen_marks(path, start)
    out = []
    for t, chapter, name in names:
        card = next((c for c in reversed(cards) if 0 < t - c <= 90), None)
        if card is not None:
            cut = sound_rise(path, card - config.CHAPTER_LOOKBACK_SECONDS, card)
        else:
            cut = picture_cut(path, t - config.MISSION_LOOKBACK_SECONDS, t - 1)
        print(f"  mission '{name}' (chapter {chapter}) named at {t:.0f} s, starts at {cut:.1f} s"
              + (f" (chapter card at {card:.0f} s)" if card is not None else ""))
        out.append({"cut": max(cut, start), "seen": t, "chapter": chapter, "name": name})
    return out


def _merge_runs(hits):
    """One screen stays up for several seconds: keep the last frame of each run."""
    ends = []
    for t in hits:
        if ends and t - ends[-1] <= 30:
            ends[-1] = t
        else:
            ends.append(t)
    return ends


def menu_spans(path, step=1.0):
    """[(start, end)] seconds where the pause menu is on screen, padded for the blur fade."""
    secs = [t for t, kind in _scan(path, 0.0, step, crop="") if kind == "menu"]
    spans = []
    for t in secs:
        if spans and t - spans[-1][1] <= step + 0.01:
            spans[-1][1] = t
        else:
            spans.append([t, t])
    return [(max(a - 1.0, 0.0), b + step + 1.0) for a, b in spans]


def _scan(path, start, step, crop):
    """OCR one frame every `step` seconds; yields (second, "end"|"menu").

    The same scan is asked for twice (mission ends, chapter cards), so it is kept once."""
    key = (path, round(start, 2), step, crop, os.path.getmtime(path) if os.path.exists(path) else 0)
    if key not in _SCANS:
        _SCANS[key] = _scan_once(path, start, step, crop)
    return _SCANS[key]


_SCANS = {}


def _scan_once(path, start, step, crop):
    if not shutil.which("tesseract"):
        print("  tesseract missing: can't read the screen")
        return []
    tmp = tempfile.mkdtemp(prefix="ocr")
    try:
        # Middle band of the screen, grey, sharpened: where the big result text sits.
        media.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}", "-i", path,
                   "-vf", f"fps=1/{step},{crop}scale=1100:-2,format=gray,eq=contrast=1.6",
                   "-q:v", "3", os.path.join(tmp, "f%06d.jpg")])
        frames = sorted(glob.glob(os.path.join(tmp, "f*.jpg")))
        if not frames:
            return []
        hits = []
        batch = 300
        for b in range(0, len(frames), batch):
            chunk = frames[b:b + batch]
            listing = os.path.join(tmp, "list.txt")
            with open(listing, "w") as f:
                f.write("\n".join(chunk) + "\n")
            out = subprocess.run(["tesseract", listing, "stdout", "--psm", "11", "-l", "eng"],
                                 capture_output=True, text=True).stdout
            pages = out.split("\f")
            for i, page in enumerate(pages[: len(chunk)]):
                t = start + (b + i) * step
                if _is_menu(page):
                    hits.append((t, "menu"))
                elif _hit(page):
                    hits.append((t, "end"))
        return hits
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def quiet_cut(path, lo, hi):
    """A calm second between lo and hi (a cutscene or loading screen) to cut a long video."""
    curve = media.loudness_curve(path)
    lo, hi = int(max(lo, 0)), int(min(hi, len(curve) - 1))
    if hi <= lo:
        return float(hi)
    import numpy as np
    window = 10
    smooth = np.convolve(curve, np.ones(window) / window, mode="same")
    return float(lo + int(np.argmin(smooth[lo:hi + 1])))
