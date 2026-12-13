"""Find where missions end: read the 'MISSION PASSED' type screen with OCR (tesseract)."""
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


def _is_chapter(text):
    """The big 'CHAPTER I' card that opens each chapter: the word alone on screen."""
    words = " ".join(_norm(text))
    tokens = [t for t in words.split() if len(t) > 2]
    return bool(re.search(r"CHAPTER", words)) and len(tokens) <= 3


def _is_menu(text):
    words = " ".join(_norm(text))
    return sum(1 for w in config.PAUSE_MENU_WORDS if w in words) >= config.PAUSE_MENU_MIN_HITS


def mission_ends(path, start=0.0):
    """Seconds (from the file's start) where an end-of-mission screen appears, after `start`."""
    hits = _scan(path, start, config.OCR_EVERY_SECONDS, crop="crop=iw*0.8:ih*0.45:iw*0.1:ih*0.2,")
    return _merge_runs([t for t, kind in hits if kind == "end"])


def chapter_logos(path, start=0.0):
    """Seconds where a chapter card ('CHAPTER I') is on screen, first frame of each."""
    hits = _scan(path, start, config.OCR_EVERY_SECONDS, crop="crop=iw*0.8:ih*0.45:iw*0.1:ih*0.2,")
    logos = []
    for t in [t for t, kind in hits if kind == "chapter"]:
        if not logos or t - logos[-1][1] > 30:
            logos.append([t, t])
        else:
            logos[-1][1] = t
    return [a for a, _ in logos]


def chapter_cut(path, logo_t, back=None):
    """Where the chapter really starts: its opening scenes run a few seconds before the card.

    The sharpest change of picture brightness in the seconds before the card (out of the last
    dark cutscene into the bright opening). Falls back to the card itself."""
    import numpy as np
    back = back or config.CHAPTER_LOOKBACK_SECONDS
    lo = max(logo_t - back, 0.0)
    fps = 5
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{lo:.2f}", "-i", path, "-t",
                          f"{logo_t - lo:.2f}", "-vf", f"fps={fps},scale=64:36,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    frames = np.frombuffer(out, dtype=np.uint8).reshape(-1, 36, 64).astype(np.float32)
    if len(frames) < 2:
        return logo_t
    change = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    i = int(np.argmax(change))
    print(f"  chapter card at {logo_t:.0f} s; opening starts at {lo + (i + 1) / fps:.1f} s "
          f"(picture change {change[i]:.0f})")
    return round(lo + (i + 1) / fps, 2)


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
    """OCR one frame every `step` seconds; yields (second, "end"|"menu"|"chapter").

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
                elif _is_chapter(page):
                    hits.append((t, "chapter"))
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
