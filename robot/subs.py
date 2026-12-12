"""English subtitles from the game's dialogue, made for free with Whisper."""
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
    wav = media.extract_audio_wav(video_path, out_path + ".wav")
    model = WhisperModel(config.WHISPER_MODEL, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(wav, language="en", vad_filter=True)
    count = 0
    with open(out_path, "w", encoding="utf-8") as f:
        for seg in segments:
            text = seg.text.strip()
            if not text:
                continue
            count += 1
            f.write(f"{count}\n{_ts(seg.start)} --> {_ts(seg.end)}\n{text}\n\n")
    return out_path if count else None
