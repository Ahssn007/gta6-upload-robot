"""English subtitles from the game's dialogue, made for free with Whisper."""
import os

from . import config, media


def _ts(seconds):
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def make_srt(video_path, out_path):
    """Returns the .srt path, or None when subtitles are off or nothing was said."""
    if not config.WHISPER_ENABLED:
        return None
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("Whisper not installed, skipping subtitles")
        return None
    try:
        wav = media.extract_audio_wav(video_path, out_path + ".wav")
        # Hand Whisper the sound itself, not a file path: its own file reader breaks
        # with some versions of the PyAV library (first real run, 12 Dec).
        audio = _read_wav(wav)
        model = WhisperModel(config.WHISPER_MODEL, device="cpu", compute_type="int8")
        segments, _ = model.transcribe(audio, language="en", vad_filter=True)
        count = 0
        with open(out_path, "w", encoding="utf-8") as f:
            for seg in segments:
                text = seg.text.strip()
                if not text:
                    continue
                count += 1
                f.write(f"{count}\n{_ts(seg.start)} --> {_ts(seg.end)}\n{text}\n\n")
        return out_path if count else None
    except Exception as exc:  # subtitles are a bonus: never stop an upload over them
        print("  subtitles skipped:", exc)
        return None


def _read_wav(path):
    """16 kHz mono 16-bit WAV -> float32 samples between -1 and 1."""
    import wave
    import numpy as np
    with wave.open(path, "rb") as w:
        if w.getframerate() != 16000 or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError(f"unexpected WAV format {w.getframerate()} Hz, {w.getnchannels()} ch")
        data = w.readframes(w.getnframes())
    return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0


def speech_seconds(srt_path, total):
    """1.0 for every second someone talks (from the subtitles), else 0.0."""
    import numpy as np
    out = np.zeros(int(total) + 1, dtype=np.float32)
    if not srt_path or not os.path.exists(srt_path):
        return None
    def sec(t):
        h, m, rest = t.strip().split(":")
        s_, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(s_) + int(ms) / 1000
    with open(srt_path, encoding="utf-8") as f:
        for line in f:
            if "-->" in line:
                a, b = line.split("-->")
                out[int(sec(a)): int(sec(b)) + 1] = 1.0
    return out
