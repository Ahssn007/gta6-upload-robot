"""Settings. Secrets come from environment variables (GitHub Secrets)."""
import os

TIMEZONE = "Asia/Riyadh"

# Riyadh times for the daily posts (24-hour clock)
SHORT_1_TIME = "13:00"
FULL_MISSION_TIME = "12:00"   # before both Shorts, so their link works
SHORT_2_TIME = "20:00"

# Every video is uploaded PRIVATE with no publish time. A later run gives it a
# publish time only after its checks pass (see robot/run.py release_ready):
# "private" (default for now): never give publish times; everything stays private.
# "schedule": give publish times to checked videos (needs Google's audit of the
# app first); switch with the GitHub variable PUBLISH_MODE.
PUBLISH_MODE = os.environ.get("PUBLISH_MODE", "private")

# Missions processed per run. 1 keeps "one full mission a day" and stays well
# inside YouTube's free daily API allowance.
MISSIONS_PER_RUN = int(os.environ.get("MISSIONS_PER_RUN", "1"))

# A mission folder is only picked up once nothing in it changed for this long,
# so a half-finished upload from the phone is never used.
FOLDER_QUIET_MINUTES = 30

# Shorts
SHORTS_PER_MISSION = 2
SHORT_SECONDS = 45            # length of each Short
SHORT_LEAD_SECONDS = 25       # how much of the Short comes before the peak
PEAK_MIN_GAP_SECONDS = 120    # two Shorts never come from the same minute
SKIP_EDGE_SECONDS = 30        # ignore the first and last 30 s of a mission
HOOK_ON_SCREEN_SECONDS = 3

# Subtitles (free, runs on the robot's own computer)
WHISPER_ENABLED = os.environ.get("WHISPER_ENABLED", "1") == "1"
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "base")

FONT_FILE = os.environ.get(
    "FONT_FILE", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

# Google
# The robot refuses to upload if it is signed in to any other channel.
YOUTUBE_CHANNEL_ID = os.environ.get("YOUTUBE_CHANNEL_ID", "UCQ57rw8OrZ6T_txeZzSogrg")
DRIVE_INBOX_ID = os.environ.get("DRIVE_INBOX_ID", "1dWYC1tRCU67Ws9A1AnEzolUtxNlAJvDV")
DRIVE_PROCESSED_ID = os.environ.get("DRIVE_PROCESSED_ID", "1FtDQhafO1bgzglomAQBuk26yFrI-rjp5")
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REFRESH_TOKEN = os.environ.get("GOOGLE_REFRESH_TOKEN", "")
# Only needed if the channel is a Brand Account: a second sign-in for Drive.
DRIVE_REFRESH_TOKEN = os.environ.get("DRIVE_REFRESH_TOKEN", "")

SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]

STATE_FILE = os.environ.get("STATE_FILE", "state/state.json")
WORK_DIR = os.environ.get("WORK_DIR", "work")

# ---------- Loose recordings ----------
# Ahsan can drop raw PS5 files straight into the Inbox, with no folders or names.
# The robot puts them in recording order and cuts the stream where each mission ends.
LOOSE_QUIET_MINUTES = 30        # wait until no new file arrived for this long
# Words of the end-of-mission screen, read with OCR. Checked on the first real recording.
MISSION_END_WORDS = [w.strip().upper() for w in os.environ.get(
    "MISSION_END_WORDS", "MISSION PASSED,MISSION COMPLETE,MISSION COMPLETED").split(",") if w.strip()]
OCR_EVERY_SECONDS = 2           # look at one frame every 2 seconds
END_PAD_SECONDS = 8             # keep a few seconds of the mission-passed screen
# If no mission end shows up, cut a long video anyway so nothing waits forever.
MIN_VIDEO_MINUTES = 40
MAX_VIDEO_MINUTES = 75
# An unfinished mission at the end of the Inbox waits this long for the next recording.
HOLD_UNFINISHED_DAYS = 3
MIN_TAIL_SECONDS = 120          # a leftover shorter than this is joined to the next video
LABELS_FILE = os.environ.get("LABELS_FILE", "state/labels.json")

# Short clips (like PS5 trophy videos) become Shorts on their own, never full videos.
CLIP_MAX_SECONDS = 90
CLIP_SHORTS_PER_DAY = 2         # only on days without a new full video
# Short files saved close together (for example the game intro trimmed on the PS5
# into pieces of up to 3 minutes) are pieces of one video, not separate Shorts:
# if files saved within RUN_GAP_MINUTES of each other add up to more than
# RUN_LONG_SECONDS, they are all treated as normal footage and joined in order.
RUN_GAP_MINUTES = 20
RUN_LONG_SECONDS = 180
# A run made only of pieces this short (the PS App sends up to 3 minutes) is a
# trimmed set, such as the game intro: it becomes one video of its own, posted
# as soon as all pieces are in, instead of waiting for more footage.
TRIMMED_PIECE_MAX_SECONDS = 185

# ---------- Copyright check before anything goes public ----------
# A video waits at least this long after upload, so YouTube's copyright scan has run.
CHECK_WAIT_HOURS = 12
# The API only shows claims that block a video. Ordinary claims (like a song in the
# game's radio) show only in YouTube Studio's Copyright column. While this is on, a video
# is released only once its id is listed in state/cleared.json, which Claude writes
# after looking at Studio. Turn off with the GitHub variable REQUIRE_COPYRIGHT_REVIEW=0.
REQUIRE_COPYRIGHT_REVIEW = os.environ.get("REQUIRE_COPYRIGHT_REVIEW", "1") == "1"
CLEARED_FILE = os.environ.get("CLEARED_FILE", "state/cleared.json")

# Pause menu: seconds that show it are cut out (seen on Ahsan's first clip).
PAUSE_MENU_WORDS = ["RETRY CHECKPOINT", "RESTART MISSION", "PHOTO STUDIO", "SETTINGS", "STORE"]
PAUSE_MENU_MIN_HITS = 2
