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


def mission_ends(path, start=0.0):
    """Seconds (from the file's start) where an end-of-mission screen appears, after `start`."""
    if not shutil.which("tesseract"):
        print("  tesseract missing: can't look for mission ends")
        return []
    step = config.OCR_EVERY_SECONDS
    tmp = tempfile.mkdtemp(prefix="ocr")
    try:
        # Middle band of the screen, grey, sharpened: where the big result text sits.
        media.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}", "-i", path,
                   "-vf", f"fps=1/{step},crop=iw*0.8:ih*0.45:iw*0.1:ih*0.2,scale=1100:-2,"
                          "format=gray,eq=contrast=1.6", "-q:v", "3",
                   os.path.join(tmp, "f%06d.jpg")])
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
                if _hit(page):
                    hits.append(start + (b + i) * step)
        # One screen stays up for several seconds: keep the last frame of each run.
        ends = []
        for t in hits:
            if ends and t - ends[-1] <= 30:
                ends[-1] = t
            else:
                ends.append(t)
        return ends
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
