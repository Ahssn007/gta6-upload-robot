"""Video work with ffmpeg: join parts, find action peaks, cut Shorts, make thumbnails."""
import json
import os
import shutil
import subprocess

import numpy as np

from . import config


def run(cmd):
    print("+", " ".join(str(c) for c in cmd[:6]), "..." if len(cmd) > 6 else "")
    subprocess.run(cmd, check=True)


def duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
        check=True, capture_output=True, text=True).stdout
    return float(json.loads(out)["format"]["duration"])


def join_parts(parts, out_path):
    """Join the PS5 parts in order. Fast copy first; re-encode if the parts differ."""
    if len(parts) == 1:
        shutil.move(parts[0], out_path)
        return out_path
    list_file = out_path + ".txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for p in parts:
            f.write("file '" + os.path.abspath(p).replace("'", "'\\''") + "'\n")
    try:
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", list_file,
             "-c", "copy", "-movflags", "+faststart", out_path])
    except subprocess.CalledProcessError:
        print("Fast join failed, re-encoding the parts")
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", list_file,
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", out_path])
    os.remove(list_file)
    for p in parts:
        if os.path.exists(p):
            os.remove(p)
    return out_path


def loudness_curve(path, rate=8000):
    """Loudness for each second of the video (game audio)."""
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(rate),
         "-f", "s16le", "-"], check=True, capture_output=True)
    samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32)
    seconds = len(samples) // rate
    if seconds == 0:
        return np.zeros(0)
    samples = samples[: seconds * rate].reshape(seconds, rate)
    rms = np.sqrt(np.mean(samples ** 2, axis=1) + 1e-9)
    return 20 * np.log10(rms + 1e-9)


def find_peaks(path, count=config.SHORTS_PER_MISSION):
    """Seconds where the action is loudest for a sustained stretch, far apart."""
    curve = loudness_curve(path)
    total = len(curve)
    if total < config.SHORT_SECONDS + 2:
        return [max(total // 2, 0)] if total else []
    window = 8
    smooth = np.convolve(curve, np.ones(window) / window, mode="same")
    edge = min(config.SKIP_EDGE_SECONDS, total // 10)
    order = np.argsort(smooth)[::-1]
    peaks = []
    for sec in order:
        sec = int(sec)
        if sec < edge or sec > total - edge:
            continue
        if all(abs(sec - p) >= config.PEAK_MIN_GAP_SECONDS for p in peaks):
            peaks.append(sec)
        if len(peaks) == count:
            break
    return sorted(peaks, key=lambda s: -smooth[s])  # strongest first


def _escape_filter_path(p):
    return p.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _wrap(text, width=16):
    """One line if short, otherwise two lines split near the middle."""
    if len(text) <= width:
        return [text]
    words = text.split()
    best = min(range(1, len(words)),
               key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))),
               default=1)
    return [" ".join(words[:best]), " ".join(words[best:])]


def cut_short(src, peak, hook_text, out_path, start=None, length=None):
    """A vertical 1080x1920 Short around a peak (or from `start` for `length` s),
    blurred fill, hook text on top."""
    total = duration(src)
    length = float(length or config.SHORT_SECONDS)
    if start is None:
        start = max(0.0, min(peak - config.SHORT_LEAD_SECONDS, total - length))
    font = _escape_filter_path(config.FONT_FILE)
    lines = _wrap(hook_text.upper())
    size = 84 if max(len(x) for x in lines) <= 16 else 70
    texts, temp_files = [], []
    for i, line in enumerate(lines):
        path = f"{out_path}.hook{i}.txt"
        with open(path, "w", encoding="utf-8") as f:
            f.write(line)
        temp_files.append(path)
        y = f"h*0.14+{i}*{int(size * 1.25)}"
        texts.append(
            f"drawtext=fontfile='{font}':textfile='{_escape_filter_path(os.path.abspath(path))}':"
            f"fontsize={size}:fontcolor=white:borderw=6:bordercolor=black:"
            f"x=(w-text_w)/2:y={y}:enable='lt(t,{config.HOOK_ON_SCREEN_SECONDS})'")
    vf = (
        "[0:v]split[a][b];"
        "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:2[bg];"
        "[b]scale=1080:-2[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2," + ",".join(texts) + ",fps=30,format=yuv420p[v]"
    )
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}", "-t", f"{length:.2f}",
         "-i", src, "-filter_complex", vf, "-map", "[v]", "-map", "0:a?",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "160k",
         "-movflags", "+faststart", out_path])
    for path in temp_files:
        os.remove(path)
    return out_path


def make_thumbnail(src, at_second, top_line, name, out_path, number=None):
    """1280x720 JPEG (growth playbook, Dec 13): an action frame, a big yellow "#4" on the
    left, the mission name (or GTA 6 WALKTHROUGH) and "NO COMMENTARY · PS5" in a bottom bar.
    Each thumbnail stays different because the frame and the number change."""
    font = _escape_filter_path(config.FONT_FILE)
    files = {}
    for key, text in (("big", f"#{number}" if number else ""),
                      ("name", (name or "GTA 6 WALKTHROUGH").upper()[:26]),
                      ("top", top_line),
                      ("tag", "NO COMMENTARY \u00b7 PS5")):
        path = f"{out_path}.{key}.txt"
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        files[key] = _escape_filter_path(os.path.abspath(path))
    vf = (
        "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
        "eq=contrast=1.18:saturation=1.35,"
        "drawbox=x=0:y=ih-250:w=iw:h=250:color=black@0.6:t=fill,"
        "drawbox=x=0:y=ih-250:w=iw:h=8:color=#FF2E88@1:t=fill,"
    )
    if number:
        vf += (f"drawtext=fontfile='{font}':textfile='{files['big']}':fontsize=200:"
               "fontcolor=#FFD400:borderw=10:bordercolor=black:x=40:y=30,")
    vf += (
        f"drawtext=fontfile='{font}':textfile='{files['top']}':fontsize=46:fontcolor=#FFD400:"
        "borderw=3:bordercolor=black:x=50:y=h-220,"
        f"drawtext=fontfile='{font}':textfile='{files['name']}':fontsize=82:fontcolor=white:"
        "borderw=5:bordercolor=black:x=50:y=h-160,"
        f"drawtext=fontfile='{font}':textfile='{files['tag']}':fontsize=36:fontcolor=#7FE7FF:"
        "borderw=3:bordercolor=black:x=52:y=h-62"
    )
    try:
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(at_second, 0):.2f}", "-i", src,
             "-frames:v", "1", "-vf", vf, "-q:v", "3", out_path])
    finally:
        for key in files:
            try:
                os.remove(f"{out_path}.{key}.txt")
            except OSError:
                pass
    return out_path


def extract_audio_wav(src, out_path):
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", "16000", out_path])
    return out_path


def trim(src, start, end, out_path):
    """Copy the part of src between start and end seconds (end=None: to the finish)."""
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{max(start, 0):.2f}", "-i", src]
    if end is not None:
        cmd += ["-t", f"{max(end - start, 0.1):.2f}"]
    cmd += ["-map", "0:v:0", "-map", "0:a?", "-c", "copy", "-avoid_negative_ts", "make_zero",
            out_path]
    run(cmd)
    return out_path


def cut_out(src, spans, out_path, precise=True):
    """Remove the given (start, end) second spans, e.g. the pause menu.

    precise=True re-encodes (exact, for short clips); False copies (fast, for long videos,
    cuts land on the nearest keyframe)."""
    total = duration(src)
    keep, pos = [], 0.0
    for a, b in sorted(spans):
        if a > pos + 0.3:
            keep.append((pos, min(a, total)))
        pos = max(pos, b)
    if pos < total - 0.3:
        keep.append((pos, total))
    if not spans:
        return src
    if not keep:
        return None
    if precise:
        parts = "".join(f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}];"
                        f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS[a{i}];"
                        for i, (a, b) in enumerate(keep))
        inputs = "".join(f"[v{i}][a{i}]" for i in range(len(keep)))
        fc = parts + f"{inputs}concat=n={len(keep)}:v=1:a=1[v][a]"
        run(["ffmpeg", "-y", "-v", "error", "-i", src, "-filter_complex", fc, "-map", "[v]",
             "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out_path])
        return out_path
    ext = os.path.splitext(src)[1]
    pieces = [trim(src, a, b, f"{out_path}.keep{i}{ext}") for i, (a, b) in enumerate(keep)]
    return join_parts(pieces, out_path)
