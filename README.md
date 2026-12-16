# GTA 6 Gameplay by Ahsan: upload robot

Every day at 10 AM Riyadh this robot takes the next mission from the Google Drive
Inbox and uploads it to YouTube:

| Riyadh time | Post |
| --- | --- |
| 12:00 PM | Full mission, in its chapter playlist and the Full Story playlist |
| 1:00 PM | Short 1, the loudest action moment, linking to the full mission |
| 8:00 PM | Short 2, the second loudest moment |

## What Ahsan does

Copy the PS5 recordings straight into **GTA 6 Recordings / Inbox**. No folders, no names.

## What the robot does

1. Waits until no new file has arrived for 30 minutes, then sorts the recordings by the
   recording time in their PS5 file names.
2. Treats any clip of 90 seconds or less (like a PS5 trophy video) as Shorts material only.
3. Reads the long recordings in order and finds where each mission ends by reading the
   "MISSION PASSED" type screen with OCR (one frame every 2 seconds). One mission = one video,
   even across several PS5 files. A mission that is still going at the end of the last file waits
   up to 3 days for the next recording.
4. If no end screen shows up for 75 minutes, it cuts at a calm moment between minute 40 and 75,
   posts that as "Part N", and leaves a note in `state/state.json`.
5. Finds the two loudest stretches, cuts two 45-second vertical Shorts, makes a thumbnail
   ("MISSION 3" or "PART 7"), writes English subtitles with Whisper, and uploads all of it with
   English, Arabic and Urdu titles and descriptions.
6. On days with no new full video, posts up to two clip Shorts instead.
7. Moves finished recordings to **Processed** and remembers exactly where it stopped inside a
   file, so footage after a mission end starts the next video.

Titles lead with the mission name once it is known, for example
"GTA 6 Mission 4: Welcome to Vice City | Walkthrough No Commentary (PS5)" and in Arabic
"تختيم قراند 6 مترجم #4 | مهمة ... | GTA 6 بدون تعليق". Before a name is known:
"GTA 6 Walkthrough Part 4 | No Commentary (PS5)".

Claude fills in `state/labels.json` at review, by mission number or by video id:
`{"missions": {"3": {"chapter": 1, "name": "Welcome to Vice City"}},
  "videos": {"<id>": {"mission": 3, "chapter": 1, "name": "...",
                      "summary": {"en": "...", "ar": "...", "ur": "..."},
                      "chapters": [["0:00", "Intro"], ["2:10", "Chase"], ["5:40", "Escape"]]}}}`
Every run (`refresh_texts`) rewrites the title, description, tags and playlists of uploaded
videos when that file, `robot/texts.py` or the subtitles change, and only then.

Subtitles: the robot uploads English and keeps it as `state/subs/<id>.en.srt`. Claude adds
`<id>.ar.srt` and `<id>.ur.srt` there; the next run uploads them. Only when both are on the
video does the title say "(Arabic & Urdu Subs)".
Folders named like `C1 M1 Mission name` still work too.

### Trimmed pieces, such as the game intro
The PlayStation App sends clips of up to 3 minutes. When several short files were saved
within 20 minutes of each other and add up to more than 3 minutes, the robot treats them
as one video: it joins them in the order they were saved and posts them as one private
video, without waiting for more footage. A lone trophy clip (90 seconds or less) still
becomes a Short. Settings: RUN_GAP_MINUTES, RUN_LONG_SECONDS, TRIMMED_PIECE_MAX_SECONDS.

## Stock: how many days of videos are banked

Ahsan plays in bursts (mostly Thursday to Saturday nights), so the robot does not make
one video a day. Each daily run turns all ready footage into private videos (up to
`MISSIONS_PER_RUN`, 6, and stops starting new ones after `RUN_BUDGET_MINUTES`, 150).
What goes public each day is decided separately, by the stock:

| Full videos banked | Pace | What goes public |
| --- | --- | --- |
| 3 or more | normal | 1 full video at 6 PM, 1 Short at 9 PM |
| 1 or 2 | stretched | 1 full video every 2nd day, 1 Short a day at 9 PM |
| 0 | shorts only | 1 Short a day at 9 PM while any are left |

So the channel slows down instead of going quiet. Each run writes the stock to:

- `state/stock.json` in this repo (committed after every run),
- the run's summary page on GitHub (with a warning when under 3 days),
- `Robot status.txt` in the "GTA 6 Recordings" Drive folder, next to the Inbox.

"Days banked" counts full videos not public yet: scheduled, ready, or still in review.
Videos held for a copyright problem don't count until they are fixed in Studio.

## Copyright check before anything goes public

Every video and Short is uploaded **private, with no publish time**. Each daily run first looks
at earlier uploads and gives a publish time only to those that passed every check:

1. At least 12 hours since upload, so YouTube's copyright scan has run.
2. The API shows it processed, not rejected, and not blocked in any country. A video that fails
   is marked **held** with a note; it waits until the claimed part is fixed in YouTube Studio
   (Erase song or Trim), which keeps the same video and its views.
3. Ordinary claims (for example a radio song) show only in Studio's Copyright column, not in the
   API. So while `REQUIRE_COPYRIGHT_REVIEW` is on (default), a video also needs its id in
   `state/cleared.json`, written by Claude after looking at Studio.
4. A Short goes out only after the full video it links to, and never two videos in one slot
   (full video 6 PM, Short 9 PM).

While `PUBLISH_MODE` is `private` (the default) nothing gets a publish time at all. Set the
GitHub variable `PUBLISH_MODE` to `schedule` once Google has audited the app.

Nothing is posted twice: a video is recorded as soon as its full upload is done.

## Files

| File | What it is |
| --- | --- |
| `robot/run.py` | The daily job, the dry run, channel setup and the weekly numbers |
| `robot/texts.py` | Every title, description, hook and playlist name in 3 languages |
| `robot/media.py` | ffmpeg work: join, trim, find peaks, Shorts, thumbnail |
| `robot/markers.py` | Finds mission ends with OCR; calm cut points |
| `robot/subs.py` | English subtitles with Whisper |
| `robot/google_api.py` | Drive and YouTube calls |
| `robot/config.py` | Times, lengths, folder ids, switches |
| `.github/workflows/daily.yml` | Runs the daily job at 07:00 UTC (10:00 Riyadh) |
| `.github/workflows/weekly.yml` | Monday report of views, watch hours and subscribers |
| `SETUP.md` | The one-time steps only the channel owner can do |

## Test without Google

```
pip install numpy
python -m robot.run dry-run --local "path/to/folder of PS5 recordings" --out dry-run-output
```
(needs ffmpeg and tesseract-ocr)

It writes the joined video, both Shorts, the thumbnail and `metadata.json` with every title and
description, so the result can be checked before anything is connected.

## Switches (GitHub > Settings > Secrets and variables > Actions > Variables)

- `PUBLISH_MODE`: `schedule` (default) sets publish times; `private` uploads and leaves videos private.
- `WHISPER_ENABLED`: `0` turns subtitles off, which makes each run faster.

## Limits to know

- Until Google audits the app, every upload from it stays **private**, whatever the schedule says.
- YouTube allows uploads over 15 minutes and custom thumbnails only on a phone-verified channel.
- Three uploads a day fit inside YouTube's free daily API allowance; that's why one mission a day is processed.
- A private GitHub repo gets 2,000 free robot minutes a month. A 1-hour mission takes roughly 30 to 60 minutes
  of robot time, mostly subtitles. If minutes run short, turn subtitles off.

## Hourly look, whole sessions, repeats and Drive space (Dec 13)

- **Every hour** a quick job (about a minute) deletes raw files that are safe to delete and
  checks the Inbox. Only when new recordings have finished uploading (no new file for 60
  minutes) does it start the heavy job, which makes private videos. Publish times are given
  only in the daily run at 10:00 AM Riyadh, so hourly runs never post extra videos.
- **Whole sessions:** files saved close together (each starting at most 20 minutes after the
  one before ended) that add up to 75 minutes or less become one video, never cut
  mid-mission (only pause menus are cut). This covers a recording trimmed on the PS5 into
  two halves to fit the USB stick: save the first half first. Longer runs are split at the
  "Mission passed" screen.
- **Repeats:** the last 30 s of each full video's sound is kept in `state/tails/`. If a new
  recording starts with the same sound (Ahsan sometimes starts recording a minute or two
  early), that part is cut. If the match isn't clear, the video is left whole.
- **Drive space:** a raw file is deleted for good (not to the Trash) once its video is on
  YouTube, processed, not blocked, and 2 hours old. Ahsan keeps the originals on his laptop.
  `Robot status.txt` shows free Drive space and what is still in the Inbox (with sizes).

## Side activities: Shorts only

Recordings dropped into the **Side activities** folder (inside "GTA 6 Recordings", next to
the Inbox; the robot makes it) become Shorts only: about one per 7 minutes of footage, 1 to 4
a file, pause menus cut. They are never numbered as Walkthrough parts and never go into a
chapter playlist; they go to the Shorts playlist and link to the full walkthrough. Their raw
files are deleted from Drive like the others once the Shorts are safely up.

## Best moments for Shorts (Dec 16)

Shorts are no longer just "the loudest 8 seconds". `robot/moments.py` scores every
recording for free with ffmpeg:

1. Sound, whole recording: loudness, and sudden bangs (a jump over the last 15 s).
   Seconds with talking (from the English subtitles) count against a spot, since talk
   usually means a cutscene, which is slow and can spoil the story.
2. Picture, only around the best-sounding spots (64x36 grey, 4 frames a second):
   fast movement counts for a spot; hard camera cuts with no bang behind them,
   black bars (letterboxed cutscene) and black screens count against it.

The best spots at least 2 minutes apart become the Shorts (walkthrough parts, clips
and Side activities alike), each tightened to its busiest 25-45 s with the peak at
least 5 s in. Every pick's scores are kept in `state/moments/` (newest 30) for tuning.
`BEST_MOMENTS=0` switches back to the old method; if the picker ever fails, the robot
uses the old method by itself. Test without posting: Actions, "Best-moments test".
