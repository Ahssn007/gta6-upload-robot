"""How mission folders are named: 'C1 M1 Mission name' (name optional)."""
import re

NAME_RE = re.compile(r"^\s*C\s*(\d+)\s*[-_ ]*\s*M\s*(\d+)\s*[-_:]*\s*(.*?)\s*$", re.IGNORECASE)
VIDEO_EXT = (".mp4", ".webm", ".mkv", ".mov")
