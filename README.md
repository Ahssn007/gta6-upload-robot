# GTA 6 Gameplay by Ahsan: upload robot

Every day at 10 AM Riyadh this robot takes the next mission from the Google Drive
Inbox and posts it to YouTube:

| Riyadh time | Post |
| --- | --- |
| 12:00 PM | Full mission, in its chapter playlist and the Full Story playlist |
| 1:00 PM | Short 1, the loudest action moment, linking to the full mission |
| 8:00 PM | Short 2, the second loudest moment |

## What it does for each mission

1. Finds the next ready folder in **GTA 6 Recordings / Inbox**, named like `C1 M1 Mission name`
   (folders still uploading are left until nothing has changed for 30 minutes).
2. Downloads the PS5 parts and joins them in time order.
3. Finds the two loudest stretches of game audio, at least 2 minutes apart.
4. Cuts two 45-second vertical Shorts (1080x1920) with a blurred fill and a hook line for 3 seconds.
5. Makes a 1280x720 thumbnail with "CHAPTER X · MISSION Y" and the mission name.
6. Writes English subtitles from the game dialogue with Whisper (free, on the robot's own computer).
7. Uploads everything with titles and descriptions in English, Arabic and Urdu, schedules the
   publish times, adds playlists, and moves the folder to **Processed**.
8. Saves its memory in `state/state.json` (part numbers, video ids, playlists, which hook is next).

Nothing is posted twice: a mission is recorded as soon as its full video is uploaded.
If the Inbox is empty, nothing is posted that day.

## Files

| File | What it is |
| --- | --- |
| `robot/run.py` | The daily job, the dry run, channel setup and the weekly numbers |
| `robot/texts.py` | Every title, description, hook and playlist name in 3 languages |
| `robot/media.py` | ffmpeg work: join, find peaks, Shorts, thumbnail |
| `robot/subs.py` | English subtitles with Whisper |
| `robot/google_api.py` | Drive and YouTube calls |
| `robot/config.py` | Times, lengths, folder ids, switches |
| `.github/workflows/daily.yml` | Runs the daily job at 07:00 UTC (10:00 Riyadh) |
| `.github/workflows/weekly.yml` | Monday report of views, watch hours and subscribers |
| `SETUP.md` | The one-time steps only the channel owner can do |

## Test without Google

```
pip install numpy
python -m robot.run dry-run --local "path/to/C1 M1 Mission name" --out dry-run-output
```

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
