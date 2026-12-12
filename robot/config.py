"""Settings. Secrets come from environment variables (GitHub Secrets)."""
import os

TIMEZONE = "Asia/Riyadh"

# Riyadh times for the daily posts (24-hour clock)
SHORT_1_TIME = "13:00"
FULL_MISSION_TIME = "12:00"   # before both Shorts, so their link works
SHORT_2_TIME = "20:00"

# "schedule": upload private with a publish time (works once Google has
# audited the app). "private": upload private and leave it there.
PUBLISH_MODE = os.environ.get("PUBLISH_MODE", "schedule")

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
