"""Settings. Secrets come from environment variables (GitHub Secrets)."""
import os

TIMEZONE = "Asia/Riyadh"

# Riyadh times for the daily posts (24-hour clock). Growth playbook, Dec 13 (Ahsan said yes):
# the full mission at 6 PM Riyadh (8 PM Pakistan), ready before the Gulf evening peak,
# and ONE Short at 9 PM (11 PM Pakistan). Leftover Shorts stay in stock for slow days.
FULL_MISSION_TIME = "18:00"   # before the Short, so its link works
SHORT_TIMES = ["21:00"]       # one Short a day; add a time here to post more
SHORT_1_TIME = SHORT_TIMES[0]   # kept for older code paths
SHORT_2_TIME = SHORT_TIMES[-1]

# Every video is uploaded PRIVATE with no publish time. A later run gives it a
# publish time only after its checks pass (see robot/run.py release_ready):
# "private" (default for now): never give publish times; everything stays private.
# "schedule": give publish times to checked videos (needs Google's audit of the
# app first); switch with the GitHub variable PUBLISH_MODE.
PUBLISH_MODE = os.environ.get("PUBLISH_MODE", "private")

# Videos made per run. Ahsan plays in bursts (mostly Thursday to Saturday nights),
# so each run turns ALL ready footage into private videos, up to this many, and
# the release step (not this number) decides how many go public each day.
# 6 full videos use about 4,500 of YouTube's 10,000 free API units a day.
MISSIONS_PER_RUN = int(os.environ.get("MISSIONS_PER_RUN", "6"))
# Stop starting new videos after this many minutes, so a run never hits the
# 300-minute job limit halfway through an upload. The rest waits for tomorrow.
RUN_BUDGET_MINUTES = int(os.environ.get("RUN_BUDGET_MINUTES", "150"))

# ---------- Stock ----------
# Stock = full videos uploaded (private) but not public yet. At the normal pace
# one goes out a day, so stock in videos = days left.
# Under LOW_STOCK_DAYS the schedule stretches by itself instead of running dry:
#   normal  (3+ full videos): 1 full video at 6 PM + 1 Short at 9 PM
#   stretch (1-2 full videos): 1 full video every 2nd day + 1 Short a day at 9 PM
#   shorts only (0 full videos): 1 Short a day at 9 PM while any are left
LOW_STOCK_DAYS = int(os.environ.get("LOW_STOCK_DAYS", "3"))
STRETCH_EVERY_DAYS = 2
STOCK_FILE = os.environ.get("STOCK_FILE", "state/stock.json")
DRIVE_STATUS_NAME = "Robot status.txt"   # written next to the Inbox folder

# A mission folder is only picked up once nothing in it changed for this long,
# so a half-finished upload from the phone is never used.
FOLDER_QUIET_MINUTES = 30

# Shorts
SHORTS_PER_MISSION = 2
SHORT_SECONDS = 45            # length of each Short
SHORT_LEAD_SECONDS = 25       # how much of the Short comes before the peak
PEAK_MIN_GAP_SECONDS = 120    # two Shorts never come from the same minute
SKIP_EDGE_SECONDS = 30
MOMENTS_DIR = "state/moments"   # score log of every best-moments pick (for tuning)
BEST_MOMENTS = os.environ.get("BEST_MOMENTS", "1") == "1"  # 0 = old loudest-stretch method        # ignore the first and last 30 s of a mission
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
LOOSE_QUIET_MINUTES = 60        # wait until no new file arrived for this long (a 4 GB file
                                # can take half an hour to upload, so halves arrive apart)
# Words of the end-of-mission screen, read with OCR. Checked on the first real recording.
MISSION_END_WORDS = [w.strip().upper() for w in os.environ.get(
    "MISSION_END_WORDS", "MISSION PASSED,MISSION COMPLETE,MISSION COMPLETED").split(",") if w.strip()]
OCR_EVERY_SECONDS = 2           # look at one frame every 2 seconds
CHAPTER_OPENING_SECONDS = 8     # Chapter 1's opening montage starts 8 s before its card (seen Dec 14)
END_PAD_SECONDS = 8             # keep a few seconds of the mission-passed screen
# If no mission end shows up, cut a long video anyway so nothing waits forever.
MIN_VIDEO_MINUTES = 40
MAX_VIDEO_MINUTES = 75
# An unfinished mission at the end of the Inbox waits this long for the next recording.
HOLD_UNFINISHED_DAYS = 3
MIN_TAIL_SECONDS = 120          # a leftover shorter than this is joined to the next video
LABELS_FILE = os.environ.get("LABELS_FILE", "state/labels.json")
# GTA 6 shows no "mission passed" screen (checked on Part 2, Dec 14). A mission starts when its
# name shows small and pink in the bottom-right corner; a chapter starts with a big pink card.
MISSIONS_FILE = os.path.join(os.path.dirname(__file__), "missions.json")
MISSION_LOOKBACK_SECONDS = 30   # a mission's opening scene starts up to this long before its name
CHAPTER_CARD_PINK = 150         # pink pixels mid-screen (160x90 frame) that make a chapter card
TITLE_CORNER_PINK = 6           # pink pixels in the bottom-right corner worth reading
# Put the on-screen mission name into titles and thumbnails. Off until Ahsan says yes to the
# new style; the robot still notes the name it read for each video (missions[...]["screen_name"]).
USE_SCREEN_NAMES = os.environ.get("USE_SCREEN_NAMES", "0") == "1"
# Subtitle files: the robot saves each full video's English subtitles here as
# <video id>.en.srt; Claude adds <video id>.ar.srt and <video id>.ur.srt at review,
# and the next run uploads them. Titles mention Arabic & Urdu subtitles only once both are up.
SUBS_DIR = os.environ.get("SUBS_DIR", "state/subs")

# Short clips (like PS5 trophy videos) become Shorts on their own, never full videos.
CLIP_MAX_SECONDS = 90
CLIP_SHORTS_PER_DAY = 6         # clips made into private Shorts per run (they join the stock)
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


# ---------- Joining, overlap, Drive space (Dec 13) ----------
# Files saved close together (a "run") that add up to MAX_VIDEO_MINUTES or less are one
# video, posted whole: Ahsan doesn't want cuts mid-mission. Only longer runs are split.
# Last seconds of each full video's sound, kept to spot a new recording that repeats them.
TAIL_SECONDS = 30
TAILS_DIR = "state/tails"
OVERLAP_SEARCH_SECONDS = 240     # look for the repeat in the first 4 minutes
OVERLAP_MATCH_SECONDS = 10
OVERLAP_MIN_MATCH = float(os.environ.get("OVERLAP_MIN_MATCH", "0.8"))
# Raw recordings are deleted from Drive for good (not to the Trash, which still uses space)
# once their video is on YouTube, processed, not blocked, and this many hours old.
# Ahsan keeps the originals on his laptop (his choice, Dec 13).
DELETE_RAW = os.environ.get("DELETE_RAW", "1") == "1"
RAW_DELETE_AFTER_HOURS = 2

# ---------- Side activities (Dec 13) ----------
# Recordings Ahsan drops into the "Side activities" folder (next to the Inbox), e.g. a
# robbery or gang fight from a finished save, become Shorts only: never a Walkthrough part,
# never in a chapter playlist. About one Short per 7 minutes of footage, 1 to 4 per file.
DRIVE_SIDE_NAME = "Side activities"
SIDE_SECONDS_PER_SHORT = 420
SIDE_MAX_SHORTS_PER_FILE = 4
SIDE_FILES_PER_RUN = int(os.environ.get("SIDE_FILES_PER_RUN", "4"))

# Prologue re-cut (Dec 14): Ahsan re-uploads the intro recordings from his laptop. Any loose
# file recorded before Part 2's first file (PS5 name time) is held for tools/recut.py and is
# never posted as a new part.
RECUT_BEFORE = "2026-12-13T00:20:00+03:00"
