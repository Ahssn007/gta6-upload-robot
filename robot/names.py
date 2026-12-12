"""Names: mission folders 'C1 M1 Mission name' (optional), and recording times in PS5 file names."""
import datetime as dt
import re
from zoneinfo import ZoneInfo

from . import config

NAME_RE = re.compile(r"^\s*C\s*(\d+)\s*[-_ ]*\s*M\s*(\d+)\s*[-_:]*\s*(.*?)\s*$", re.IGNORECASE)
VIDEO_EXT = (".mp4", ".webm", ".mkv", ".mov")

# PS5 names copies like "Grand Theft Auto VI_20261212203015.mp4"; phones and PCs
# often use "2026-12-12 20-30-15" or "20261212_203015".
_TIME_RES = [
    re.compile(r"(?<!\d)(20\d{2})(\d{2})(\d{2})[_\- T]?(\d{2})(\d{2})(\d{2})(?!\d)"),
    re.compile(r"(?<!\d)(20\d{2})[-_.](\d{2})[-_.](\d{2})[ _T-]+(\d{2})[-_.:](\d{2})[-_.:](\d{2})(?!\d)"),
]


def recorded_at(file_name, fallback_iso=None):
    """When a recording was made, from its name; else the fallback (Drive's createdTime).

    The clock in a PS5 or phone file name is local (Riyadh) time, while Drive's
    createdTime is UTC, so the name's time is read as Riyadh time."""
    for rx in _TIME_RES:
        m = rx.search(file_name)
        if m:
            try:
                return dt.datetime(*map(int, m.groups()), tzinfo=ZoneInfo(config.TIMEZONE))
            except ValueError:
                pass
    if fallback_iso:
        return dt.datetime.fromisoformat(fallback_iso.replace("Z", "+00:00"))
    return dt.datetime.max.replace(tzinfo=dt.timezone.utc)
