"""Best-moments test (run by hand): posts NOTHING to YouTube.

Takes a recording from Drive, finds Short spots with the old method (loudest stretch)
and the new best-moments picker, and hands over for comparison:
  - a text report: each pick's time, length, score and why
  - a picture sheet per pick (8 frames across the Short)
  - the new picks cut as real Shorts (MP4), so they can be watched
All of it goes into the run's downloadable "moments-test" bundle; the report and the
picture sheets also go to "Robot checks" in Drive.

  source = part2 : Part 2's two raw files (still kept in Drive for the re-cut)
  source = inbox : the newest recording session waiting in the Inbox (nothing is moved)
"""
import datetime as dt
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.getcwd())
from robot import config, media, moments, run, state as state_mod, subs  # noqa: E402
from robot.google_api import Google  # noqa: E402

SOURCE = (sys.argv[1] if len(sys.argv) > 1 else "part2").strip()
SHOW = int(sys.argv[2]) if len(sys.argv) > 2 else 4
OUT = "moments-test"


def mmss(s):
    return moments._mmss(s)


def sheet(path, start, length, out, label):
    step = max(length / 8, 0.5)
    vf = (f"fps=1/{step:.3f},scale=480:-2,"
          f"drawtext=fontfile='{config.FONT_FILE}':text='%{{pts\\:hms\\:{start:.2f}}}':"
          f"x=8:y=8:fontsize=26:fontcolor=white:borderw=3,tile=4x2")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.2f}", "-i", path, "-t",
                    f"{length:.2f}", "-vf", vf, "-frames:v", "1", out], check=False)
    return out if os.path.exists(out) else None


def main():
    g = Google()
    st = state_mod.load(config.STATE_FILE)
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    work = os.path.join(config.WORK_DIR, "moments-test")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    if SOURCE == "part2":
        raws = sorted(((fid, r) for fid, r in st.get("raw", {}).items()
                       if r.get("key") == "P2" and not r.get("deleted")), key=lambda x: x[1]["name"])
        files = [{"id": fid, "name": r["name"]} for fid, r in raws]
    else:
        loose, _ = run.DriveSource(g).files()
        files = [f for f in loose if not run.is_clip(f)]
        files.sort(key=lambda f: f["recorded"])
    if not files:
        raise SystemExit(f"No recording found for source '{SOURCE}'.")
    parts = []
    for i, f in enumerate(files):
        ext = os.path.splitext(f["name"])[1].lower()
        print("downloading", f["name"])
        parts.append(g.download(f["id"], os.path.join(work, f"p{i}{ext}")))
    joined = media.join_parts(parts, os.path.join(work, "joined.mp4"))
    total = media.duration(joined)
    print(f"recording: {len(files)} file(s), {total / 60:.1f} min")

    srt = subs.make_srt(joined, os.path.join(work, "english.srt"))
    speech = subs.speech_seconds(srt, total) if srt else None
    talk = f"{int(speech.mean() * 100)}% of seconds have talking" if speech is not None else "no subtitles"

    old = media.find_peaks(joined, count=config.SHORTS_PER_MISSION)
    t0 = dt.datetime.now()
    new = moments.pick(joined, SHOW, speech=speech,
                       log_path=os.path.join(OUT, "scores.json"), label=f"test-{SOURCE}")
    took = (dt.datetime.now() - t0).total_seconds()

    stamp = dt.datetime.now(run.TZ).strftime("%Y%m%d-%H%M")
    lines = [f"Best-moments test {stamp} Riyadh, source {SOURCE}",
             f"Recording: {', '.join(f['name'] for f in files)} ({total / 60:.1f} min; {talk})",
             f"Picker took {took:.0f} s", "",
             f"OLD method (loudest 8 s, Short = 25 s before to 20 s after), "
             f"{config.SHORTS_PER_MISSION} Shorts:"]
    for i, p in enumerate(old):
        start = max(0.0, min(p - config.SHORT_LEAD_SECONDS, total - config.SHORT_SECONDS))
        lines.append(f"  old {i + 1}: {mmss(start)}-{mmss(start + config.SHORT_SECONDS)}")
        sh = sheet(joined, start, config.SHORT_SECONDS, os.path.join(OUT, f"old{i + 1}.jpg"), "old")
        if sh:
            g.put_check_file(st, sh, "image/jpeg")
    lines += ["", f"NEW best moments (top {SHOW}; the robot posts the first "
                  f"{config.SHORTS_PER_MISSION}):"]
    for i, mo in enumerate(new):
        w = mo["why"]
        lines.append(f"  new {i + 1}: {mmss(mo['start'])}-{mmss(mo['start'] + mo['length'])} "
                     f"({mo['length']:.0f} s) score {mo['score']}: {moments.describe(mo)}")
        lines.append(f"         loud {w['loud']}, bangs {w['bangs']}, motion {w['motion']}, "
                     f"talk {w['talk']}, cutscene cuts {w['cutscene_cuts']}, bars {w['bars']}, "
                     f"dark {w['dark']}")
        sh = sheet(joined, mo["start"], mo["length"], os.path.join(OUT, f"new{i + 1}.jpg"), "new")
        if sh:
            g.put_check_file(st, sh, "image/jpeg")
        media.cut_short(joined, mo["peak"], "BEST MOMENT TEST", os.path.join(OUT, f"new{i + 1}.mp4"),
                        start=mo["start"], length=mo["length"])
    report = os.path.join(OUT, f"moments-test-{stamp}.txt")
    with open(report, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    g.put_check_file(st, report, "text/plain")
    state_mod.save(config.STATE_FILE, st)


if __name__ == "__main__":
    main()
