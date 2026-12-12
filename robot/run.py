"""Entry point.

  python -m robot.run daily                 # the daily job (GitHub Actions runs this)
  python -m robot.run dry-run --local DIR   # test on a folder of videos, no Google needed
  python -m robot.run setup-channel         # one time: channel description in 3 languages
  python -m robot.run weekly                # writes reports/weekly-<date>.md
"""
import argparse
import datetime as dt
import glob
import json
import os
import shutil
from zoneinfo import ZoneInfo

from . import config, media, state as state_mod, subs, texts

TZ = ZoneInfo(config.TIMEZONE)


def next_slot(hhmm, now=None, min_lead_minutes=20):
    """The next time today (or tomorrow) at hh:mm Riyadh, at least 20 minutes away."""
    now = now or dt.datetime.now(TZ)
    h, m = map(int, hhmm.split(":"))
    slot = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if slot - now < dt.timedelta(minutes=min_lead_minutes):
        slot += dt.timedelta(days=1)
    return slot


def mission_key(c, m):
    return f"C{c}M{m}"


def build_mission_package(joined, work, chapter, mission, name, st):
    """Everything except uploading: Shorts, thumbnail, subtitles and all texts."""
    peaks = media.find_peaks(joined)
    shorts = []
    for i, peak in enumerate(peaks):
        hook = texts.HOOKS[(st["hook_index"] + i) % len(texts.HOOKS)]
        path = media.cut_short(joined, peak, hook["en"], os.path.join(work, f"short{i + 1}.mp4"))
        shorts.append({"path": path, "peak": peak, "hook": hook})
    thumb_at = peaks[0] if peaks else media.duration(joined) / 2
    thumb = media.make_thumbnail(joined, thumb_at, chapter, mission, name,
                                 os.path.join(work, "thumbnail.jpg"))
    srt = subs.make_srt(joined, os.path.join(work, "english.srt"))
    part = st["next_part"]
    titles = {lang: texts.mission_title(lang, part, chapter, mission, name) for lang in texts.LANGS}
    return {"part": part, "shorts": shorts, "thumbnail": thumb, "srt": srt, "titles": titles}


def mission_links(st, chapter):
    links = {}
    prev = st.get("last_mission_key")
    if prev and st["missions"].get(prev, {}).get("video_id"):
        links["prev"] = "https://youtu.be/" + st["missions"][prev]["video_id"]
    if st["playlists"].get("full"):
        links["full"] = "https://www.youtube.com/playlist?list=" + st["playlists"]["full"]
    if st["playlists"].get(f"chapter-{chapter}"):
        links["chapter"] = "https://www.youtube.com/playlist?list=" + st["playlists"][f"chapter-{chapter}"]
    return links


def daily():
    if not (config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET and config.GOOGLE_REFRESH_TOKEN):
        print("Google keys are not in GitHub Secrets yet (see SETUP.md). Nothing to do today.")
        return
    from .google_api import Google
    g = Google()
    st = state_mod.load(config.STATE_FILE)
    folders, problems = g.mission_folders()
    for folder_name, reason in problems.items():
        if st["skipped"].get(folder_name) != reason:
            print(f"SKIPPED folder '{folder_name}': {reason}")
            st["skipped"][folder_name] = reason
    for key, info in st["missions"].items():
        if not info.get("complete", True):
            print(f"WARNING {key} stopped halfway last time (full video {info.get('video_id')}); "
                  "check it by hand.")
    todo = [f for f in folders if mission_key(f["chapter"], f["mission"]) not in st["missions"]]
    if not todo:
        print("Inbox has no new mission ready. Nothing posted today.")
        state_mod.save(config.STATE_FILE, st)
        return
    for folder in todo[: config.MISSIONS_PER_RUN]:
        process_mission(g, st, folder)
        state_mod.save(config.STATE_FILE, st)  # save after every mission
    print(f"{max(len(todo) - config.MISSIONS_PER_RUN, 0)} more mission(s) waiting in the Inbox.")


def process_mission(g, st, folder):
    c, m, name = folder["chapter"], folder["mission"], folder["name"]
    key = mission_key(c, m)
    work = os.path.join(config.WORK_DIR, key)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    print(f"== {key} {name} ({len(folder['files'])} part(s))")

    parts = []
    for i, f in enumerate(folder["files"]):
        ext = os.path.splitext(f["name"])[1].lower()
        parts.append(g.download(f["id"], os.path.join(work, f"part{i:02}{ext}")))
    joined = media.join_parts(parts, os.path.join(work, "mission.mp4"))
    pkg = build_mission_package(joined, work, c, m, name, st)

    # Playlists first, so the description can link to them.
    full_pl = g.playlist(st, "full", "full")
    chapter_pl = g.playlist(st, f"chapter-{c}", "chapter", c)
    shorts_pl = g.playlist(st, "shorts", "shorts")
    links = mission_links(st, c)
    descriptions = {lang: texts.mission_description(lang, st["opener_index"], c, m, name, links)
                    for lang in texts.LANGS}

    video_id = g.upload_video(joined, pkg["titles"], descriptions, next_slot(config.FULL_MISSION_TIME))
    g.set_thumbnail(video_id, pkg["thumbnail"])
    if pkg["srt"]:
        try:
            g.add_captions(video_id, pkg["srt"])
        except Exception as exc:
            print("  captions not added:", exc)
    g.add_to_playlist(full_pl, video_id)
    g.add_to_playlist(chapter_pl, video_id)
    # Record it now, so a crash later never uploads this mission twice.
    st["missions"][key] = {"part": pkg["part"], "name": name, "video_id": video_id,
                           "shorts": [], "complete": False}
    state_mod.save(config.STATE_FILE, st)

    url = "https://youtu.be/" + video_id
    short_ids = []
    slots = [config.SHORT_1_TIME, config.SHORT_2_TIME]
    for i, short in enumerate(pkg["shorts"]):
        titles = {lang: texts.short_title(lang, short["hook"]) for lang in texts.LANGS}
        descs = {lang: texts.short_description(lang, url, c, m, name) for lang in texts.LANGS}
        sid = g.upload_video(short["path"], titles, descs, next_slot(slots[i % len(slots)]),
                             is_short=True)
        g.add_to_playlist(shorts_pl, sid)
        short_ids.append(sid)

    g.move_to_processed(folder["id"])
    st["missions"][key] = {"part": pkg["part"], "name": name, "video_id": video_id,
                           "shorts": short_ids, "complete": True,
                           "uploaded_at": dt.datetime.now(TZ).isoformat()}
    st["next_part"] += 1
    st["hook_index"] = (st["hook_index"] + len(pkg["shorts"])) % len(texts.HOOKS)
    st["opener_index"] += 1
    st["last_mission_key"] = key
    shutil.rmtree(work, ignore_errors=True)
    print(f"Done {key}: full {video_id}, shorts {short_ids}")


def dry_run(local_dir, out_dir):
    """Same steps on a local folder 'C1 M1 Name' of videos; writes files instead of uploading."""
    from .names import NAME_RE, VIDEO_EXT
    st = state_mod.load(os.path.join(out_dir, "state.json"))
    folder = os.path.basename(os.path.normpath(local_dir))
    match = NAME_RE.match(folder)
    if not match:
        raise SystemExit(f"Folder name must start like 'C1 M1': {folder}")
    c, m, name = int(match.group(1)), int(match.group(2)), match.group(3).strip()
    work = os.path.join(out_dir, mission_key(c, m))
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    parts = []
    for i, src in enumerate(sorted(p for p in glob.glob(os.path.join(local_dir, "*"))
                                   if p.lower().endswith(VIDEO_EXT))):
        dst = os.path.join(work, f"part{i:02}{os.path.splitext(src)[1].lower()}")
        shutil.copy(src, dst)
        parts.append(dst)
    joined = media.join_parts(parts, os.path.join(work, "mission.mp4"))
    pkg = build_mission_package(joined, work, c, m, name, st)
    links = mission_links(st, c)
    meta = {
        "full": {"titles": pkg["titles"],
                 "descriptions": {lang: texts.mission_description(lang, st["opener_index"], c, m, name, links)
                                  for lang in texts.LANGS},
                 "publish_at": next_slot(config.FULL_MISSION_TIME).isoformat(),
                 "length_seconds": round(media.duration(joined))},
        "shorts": [{"file": os.path.basename(s["path"]), "peak_second": s["peak"],
                    "titles": {lang: texts.short_title(lang, s["hook"]) for lang in texts.LANGS},
                    "descriptions": {lang: texts.short_description(lang, "https://youtu.be/<full>", c, m, name)
                                     for lang in texts.LANGS}}
                   for s in pkg["shorts"]],
        "subtitles": bool(pkg["srt"]),
    }
    with open(os.path.join(work, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(json.dumps(meta, ensure_ascii=False, indent=2))


def weekly():
    if not config.GOOGLE_REFRESH_TOKEN:
        print("Google keys are not in GitHub Secrets yet (see SETUP.md).")
        return
    from .google_api import Google
    report, totals = Google().weekly_numbers()
    today = dt.date.today().isoformat()
    os.makedirs("reports", exist_ok=True)
    cols = [h["name"] for h in report.get("columnHeaders", [])]
    lines = [f"# Weekly numbers {today}", "", "| " + " | ".join(cols) + " |",
             "|" + " --- |" * len(cols)]
    for row in report.get("rows", []):
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    t = (totals.get("rows") or [[0, 0, 0]])[0]
    lines += ["", f"Last 12 months: {round(t[0] / 60)} watch hours (goal 4,000), "
                  f"net subscribers {t[1] - t[2]} (goal 1,000)."]
    path = f"reports/weekly-{today}.md"
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["daily", "dry-run", "setup-channel", "weekly"])
    ap.add_argument("--local", help="dry-run: a folder named like 'C1 M1 Name' holding videos")
    ap.add_argument("--out", default="dry-run-output")
    args = ap.parse_args()
    if args.command == "daily":
        daily()
    elif args.command == "dry-run":
        if not args.local:
            raise SystemExit("--local is required for dry-run")
        dry_run(args.local, args.out)
    elif args.command == "setup-channel":
        from .google_api import Google
        print("Channel set up:", Google().setup_channel())
    elif args.command == "weekly":
        weekly()


if __name__ == "__main__":
    main()
