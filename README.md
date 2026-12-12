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

Titles: "GTA 6 Walkthrough Part 3 - Mission 3 (No Commentary)". Chapter numbers and mission
names are added from `state/labels.json` once known:
`{"missions": {"3": {"chapter": 1, "name": "Welcome to Vice City"}}}`.
Folders named like `C1 M1 Mission name` still work too.

Uploads stay private while `PUBLISH_MODE` is `private` (the default). Set the GitHub variable
`PUBLISH_MODE` to `schedule` to give them publish times.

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
