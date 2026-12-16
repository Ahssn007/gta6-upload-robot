"""Entry point.

  python -m robot.run daily                 # the daily job (GitHub Actions runs this)
  python -m robot.run dry-run --local DIR   # test on a folder of videos, no Google needed
  python -m robot.run setup-channel         # one time: channel description in 3 languages
  python -m robot.run weekly                # writes reports/weekly-<date>.md
  python -m robot.run look                  # hourly: delete safe raw files, any new footage?
  python -m robot.run process               # make new videos from the Inbox, no publish times
"""
import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import shutil
from zoneinfo import ZoneInfo

from . import cleanup, config, media, state as state_mod, subs, texts
from .status import stock_text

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


def top_line(n, c, m):
    if c and m:
        return f"CHAPTER {c} · MISSION {m}"
    if m:
        return f"MISSION {m}"
    return f"PART {n}"


def load_labels(section="missions"):
    """state/labels.json: what Claude adds at review, read fresh every run.

    {"missions": {"3": {"chapter": 1, "name": "Welcome to Vice City"}},
     "videos": {"<video id>": {"mission": 3, "chapter": 1, "name": "...",
                               "summary": {"en": "...", "ar": "...", "ur": "..."},
                               "chapters": [["0:00", "Intro"], ["2:10", "Chase"], ...]}}}"""
    try:
        with open(config.LABELS_FILE, encoding="utf-8") as f:
            return json.load(f).get(section, {})
    except (OSError, ValueError):
        return {}


def note(st, text):
    stamp = dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    print("NOTE:", text)
    st["notes"] = (st.get("notes") or [])[-30:] + [f"{stamp} {text}"]


def choose_moments(path, count, speech=None, label=""):
    """Where the Shorts come from: the best-moments picker, or the old loudest
    stretch if it is switched off or fails. [{start or None, length or None, peak}]"""
    if config.BEST_MOMENTS:
        try:
            from . import moments
            safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label)[:60]
            log = os.path.join(config.MOMENTS_DIR, f"{dt.datetime.now(TZ):%Y%m%d-%H%M}-{safe}.json")
            picks = moments.pick(path, count, speech=speech, log_path=log, label=label)
            moments.keep_log_dir()
            if picks:
                return picks
        except Exception as exc:  # never lose a Short over the picker
            print("  best-moments picker failed, using the loudest stretch:", exc)
    return [{"start": None, "length": None, "peak": p} for p in media.find_peaks(path, count=count)]


def build_package(joined, work, n, c, m, name, st):
    """Everything except uploading: Shorts, thumbnail, subtitles and all texts."""
    # subtitles first: where people talk tells the picker where the cutscenes are
    srt = subs.make_srt(joined, os.path.join(work, "english.srt"))
    speech = subs.speech_seconds(srt, media.duration(joined)) if srt else None
    picks = choose_moments(joined, config.SHORTS_PER_MISSION, speech, label=f"P{n}")
    shorts = []
    for i, mo in enumerate(picks):
        hook = texts.HOOKS[(st["hook_index"] + i) % len(texts.HOOKS)]
        path = media.cut_short(joined, mo["peak"], hook["en"], os.path.join(work, f"short{i + 1}.mp4"),
                               start=mo["start"], length=mo["length"])
        shorts.append({"path": path, "peak": mo["peak"], "hook": hook})
    thumb_at = picks[0]["peak"] if picks else media.duration(joined) / 2
    thumb = media.make_thumbnail(joined, thumb_at, top_line(n, c, m), name,
                                 os.path.join(work, "thumbnail.jpg"), number=m or n)
    titles = {lang: texts.mission_title(lang, n, c, m, name) for lang in texts.LANGS}
    return {"shorts": shorts, "thumbnail": thumb, "srt": srt, "titles": titles}


def video_links(st, chapter):
    links = {}
    prev = st.get("last_mission_key")
    if prev and st["missions"].get(prev, {}).get("video_id"):
        links["prev"] = "https://youtu.be/" + st["missions"][prev]["video_id"]
    if st["playlists"].get("full"):
        links["full"] = "https://www.youtube.com/playlist?list=" + st["playlists"]["full"]
    if chapter and st["playlists"].get(f"chapter-{chapter}"):
        links["chapter"] = "https://www.youtube.com/playlist?list=" + st["playlists"][f"chapter-{chapter}"]
    return links


def publish(g, st, joined, work, key, c, m, name, after_full_upload=None):
    """Upload the full video and its Shorts. after_full_upload(st) runs (and is saved)
    right after the full video is up, so a crash later never posts the same footage twice."""
    n = st["next_part"]
    pkg = build_package(joined, work, n, c, m, name, st)
    full_pl = g.playlist(st, "full", "full")
    chapter_pl = g.playlist(st, f"chapter-{c}", "chapter", c) if c else None
    shorts_pl = g.playlist(st, "shorts", "shorts")
    links = video_links(st, c)
    descriptions = {lang: texts.mission_description(lang, st["opener_index"], n, c, m, name, links)
                    for lang in texts.LANGS}
    video_id = g.upload_video(joined, pkg["titles"], descriptions)
    enqueue(st, video_id, "full", config.FULL_MISSION_TIME, key)
    g.set_thumbnail(video_id, pkg["thumbnail"])
    if pkg["srt"]:
        try:
            g.add_captions(video_id, pkg["srt"])
        except Exception as exc:
            print("  captions not added:", exc)
        try:  # kept so Claude can translate it into Arabic and Urdu at review
            os.makedirs(config.SUBS_DIR, exist_ok=True)
            shutil.copy(pkg["srt"], os.path.join(config.SUBS_DIR, f"{video_id}.en.srt"))
        except OSError as exc:
            print("  English subtitles not kept:", exc)
    g.add_to_playlist(full_pl, video_id)
    if chapter_pl:
        g.add_to_playlist(chapter_pl, video_id)
    st["missions"][key] = {"part": n, "chapter": c, "mission": m, "name": name,
                           "video_id": video_id, "shorts": [], "complete": False,
                           "opener": st["opener_index"]}
    st["next_part"] += 1
    if after_full_upload:
        after_full_upload(st)
    state_mod.save(config.STATE_FILE, st)

    url = "https://youtu.be/" + video_id
    short_ids = []
    slots = list(config.SHORT_TIMES)
    for i, short in enumerate(pkg["shorts"]):
        titles = {lang: texts.short_title(lang, short["hook"]) for lang in texts.LANGS}
        descs = {lang: texts.short_description(lang, url, n, c, m, name) for lang in texts.LANGS}
        sid = g.upload_video(short["path"], titles, descs, is_short=True)
        enqueue(st, sid, "short", slots[i % len(slots)], key, parent=video_id)
        g.add_to_playlist(shorts_pl, sid)
        short_ids.append(sid)
    st["missions"][key].update({"shorts": short_ids, "complete": True,
                                "uploaded_at": dt.datetime.now(TZ).isoformat()})
    st["hook_index"] = (st["hook_index"] + len(pkg["shorts"])) % len(texts.HOOKS)
    st["opener_index"] += 1
    st["last_mission_key"] = key
    print(f"Done {key}: {pkg['titles']['en']} -> full {video_id}, shorts {short_ids}")


def enqueue(st, video_id, kind, slot, key, parent=None):
    st.setdefault("queue", []).append({
        "id": video_id, "kind": kind, "slot": slot, "key": key, "parent": parent,
        "uploaded": dt.datetime.now(dt.timezone.utc).isoformat(), "state": "waiting", "reason": ""})


def load_cleared():
    try:
        with open(config.CLEARED_FILE, encoding="utf-8") as f:
            return set(json.load(f).get("videos", []))
    except (OSError, ValueError):
        return set()


def _future(e, now):
    return e["state"] == "released" and e.get("publish_at") and \
        dt.datetime.fromisoformat(e["publish_at"]) > now


def count_stock(st, checks=None, cleared=None, now=None):
    """How many videos are made but not public yet, split by kind and by what they wait on.

    scheduled: has a publish time still ahead; ready: could get one today;
    in_review: uploaded, waiting for YouTube's processing, the 12-hour wait or the
    copyright review; held: a copyright problem, fixed only by hand in Studio (not stock)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    checks = checks or {}
    cleared = load_cleared() if cleared is None else cleared
    out = {}
    for kind in ("full", "short"):
        es = [e for e in st.get("queue") or [] if e["kind"] == kind]
        waiting = [e for e in es if e["state"] == "waiting"]
        ready = [e for e in waiting
                 if checks.get(e["id"], ("wait",))[0] == "ok"
                 and now - dt.datetime.fromisoformat(e["uploaded"]) >= dt.timedelta(hours=config.CHECK_WAIT_HOURS)
                 and (not config.REQUIRE_COPYRIGHT_REVIEW or e["id"] in cleared)]
        out[kind] = {"scheduled": sum(1 for e in es if _future(e, now)),
                     "ready": len(ready),
                     "in_review": len(waiting) - len(ready),
                     "held": sum(1 for e in es if e["state"] == "held")}
        out[kind]["total"] = out[kind]["scheduled"] + out[kind]["ready"] + out[kind]["in_review"]
    full, shorts = out["full"]["total"], out["short"]["total"]
    if full >= config.LOW_STOCK_DAYS:
        pace = "normal"
    elif full:
        pace = "stretched"
    elif shorts:
        pace = "shorts only"
    else:
        pace = "empty"
    out["pace"] = pace
    out["full_days"] = full                      # at the normal pace, 1 full video a day
    out["shorts_days"] = round(shorts / len(config.SHORT_TIMES), 1)  # Shorts a day = SHORT_TIMES
    # How long the stock really lasts at the pace it now runs at.
    out["days_left"] = full if pace == "normal" else full * config.STRETCH_EVERY_DAYS if full else (
        shorts if pace == "shorts only" else 0)
    out["low"] = full < config.LOW_STOCK_DAYS
    return out


def release_ready(g, st):
    """Give publish times only to private uploads whose copyright check is clear.

    Order matters: a Short that links to a full video waits for that video. How many go out
    a day depends on the stock (see config LOW_STOCK_DAYS): normally one full video (6 PM)
    and one Short (9 PM); with little stock left, a full video every 2nd day and one
    Short a day, so the channel keeps posting instead of going quiet. Returns the stock."""
    queue = st.setdefault("queue", [])
    open_ = [e for e in queue if e["state"] in ("waiting", "held")]
    now = dt.datetime.now(dt.timezone.utc)
    checks = g.check_videos([e["id"] for e in open_]) if open_ else {}
    cleared = load_cleared()
    by_id = {e["id"]: e for e in queue}
    for e in open_:
        state, reason = checks.get(e["id"], ("wait", "no answer"))
        if state == "problem" and e["state"] != "held":
            e["state"], e["reason"] = "held", reason
            note(st, f"HELD {e['kind']} {e['id']} ({e['key']}): {reason}. Fix it in YouTube Studio "
                     "(Erase song or Trim) before it can go public.")
        elif e["state"] == "held" and state == "ok" and e["id"] in cleared:
            e["state"], e["reason"] = "waiting", ""  # fixed in Studio and checked again
    stock = count_stock(st, checks, cleared, now)
    if config.PUBLISH_MODE != "schedule":
        print(f"{len([e for e in queue if e['state'] == 'waiting'])} private video(s) waiting; "
              "PUBLISH_MODE is 'private', so none get a publish time.")
        return stock
    pace = stock["pace"]
    if pace == "normal":
        full_left, slots_left = 1, list(config.SHORT_TIMES)
    else:
        full_left, slots_left = (1 if pace == "stretched" else 0), [config.SHORT_2_TIME]
        last_full = max((dt.datetime.fromisoformat(e["publish_at"]) for e in queue
                         if e["kind"] == "full" and e["state"] == "released"), default=None)
        if full_left and last_full and next_slot(config.FULL_MISSION_TIME) - last_full < \
                dt.timedelta(days=config.STRETCH_EVERY_DAYS) - dt.timedelta(hours=1):
            full_left = 0  # stretched: the last full video went out less than 2 days ago
        print(f"Stock is low ({stock['full']['total']} full video(s)): pace '{pace}'.")
    for e in queue:
        if e["state"] != "waiting":
            continue
        age = now - dt.datetime.fromisoformat(e["uploaded"])
        if age < dt.timedelta(hours=config.CHECK_WAIT_HOURS):
            continue
        if checks.get(e["id"], ("wait",))[0] != "ok":
            continue
        if e.get("parent") and by_id.get(e["parent"], {}).get("state") != "released":
            continue
        if config.REQUIRE_COPYRIGHT_REVIEW and e["id"] not in cleared:
            continue
        if e["kind"] == "full":
            if not full_left:
                continue
            slot = config.FULL_MISSION_TIME
            full_left -= 1
        else:
            if not slots_left:
                continue
            slot = slots_left.pop(0)
        when = next_slot(slot)
        taken = {x.get("publish_at") for x in queue if x["state"] == "released"}
        parent_at = by_id.get(e.get("parent"), {}).get("publish_at")
        # Never two videos in one slot, and a Short only after the video it links to.
        while when.isoformat() in taken or (parent_at and when <= dt.datetime.fromisoformat(parent_at)):
            when += dt.timedelta(days=1)
        g.release(e["id"], when)
        e["state"], e["publish_at"] = "released", when.isoformat()
        print(f"Released {e['kind']} {e['id']} ({e['key']}) for {when:%Y-%m-%d %H:%M} Riyadh")
    left = [e for e in queue if e["state"] == "waiting"]
    if left:
        need = [e["id"] for e in left if config.REQUIRE_COPYRIGHT_REVIEW and e["id"] not in cleared]
        print(f"{len(left)} video(s) still private; {len(need)} wait for the copyright review in Studio.")
    return stock


def write_stock(g, st, stock):
    """Show the stock where Claude can read it: state/stock.json (in the repo), the run's
    summary page on GitHub, and 'Robot status.txt' in Drive next to the Inbox."""
    stock = dict(stock, checked=dt.datetime.now(TZ).isoformat(timespec="minutes"),
                 publish_mode=config.PUBLISH_MODE)
    os.makedirs(os.path.dirname(config.STOCK_FILE) or ".", exist_ok=True)
    with open(config.STOCK_FILE, "w", encoding="utf-8") as fh:
        json.dump(stock, fh, indent=2)
        fh.write("\n")
    text = stock_text(stock)
    print(text)
    if stock["low"]:
        print(f"::warning::Stock is low: {stock['full_days']} day(s) of full videos banked "
              f"(pace '{stock['pace']}').")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("```\n" + text + "```\n")
    if g:
        try:
            st["status_file_id"] = g.write_status(text, st.get("status_file_id"))
        except Exception as exc:  # the stock file in the repo still has it
            print("  Drive status file not written:", exc)


def inbox_left(g, st):
    """Raw footage in the Inbox that is not a video yet (still arriving, or held for the rest)."""
    try:
        files, _ = g.loose_files()
    except Exception as exc:
        print("  could not list the Inbox:", exc)
        return {}
    used, clips = set(st.get("used_files") or []), st.get("clips") or {}
    left = [f for f in files if f["id"] not in used and f["id"] not in clips]
    st["inbox_waiting"] = sorted(f["id"] for f in left)  # so the hourly look won't redo them
    gb = 1024 ** 3
    return {"inbox_files": len(left),
            "inbox_minutes": round(sum(f.get("duration") or 0 for f in left) / 60),
            "inbox_gb": round(sum(int(f.get("size") or 0) for f in left) / gb, 1),
            "inbox_list": [f"{f['name']}: {round((f.get('duration') or 0) / 60, 1)} min, "
                           f"{round(int(f.get('size') or 0) / gb, 2)} GB" for f in left]}


def daily(release=True):
    """release=False (the hourly processing run): make new private videos, delete safe raw
    files, but give nothing a publish time; only the daily run does that, once a day."""
    if not (config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET and config.GOOGLE_REFRESH_TOKEN):
        print("Google keys are not in GitHub Secrets yet (see SETUP.md). Nothing to do today.")
        return
    from .google_api import Google
    g = Google()
    st = state_mod.load(config.STATE_FILE)
    for key, info in st["missions"].items():
        if not info.get("complete", True):
            print(f"WARNING {key} stopped halfway last time (full video {info.get('video_id')}); "
                  "check it by hand.")
    # 0) Names, summaries, chapters and Arabic/Urdu subtitles Claude added at review.
    try:
        refresh_texts(g, st)
    except Exception as exc:
        print("  texts not refreshed:", exc)
    state_mod.save(config.STATE_FILE, st)
    # 0b) Publish times only for earlier uploads whose copyright check is clear.
    if release:
        release_ready(g, st)
        state_mod.save(config.STATE_FILE, st)
    # 1-3) Turn every ready recording into private stock, within the time budget.
    start = dt.datetime.now(dt.timezone.utc)

    def time_left():
        used = dt.datetime.now(dt.timezone.utc) - start
        if used < dt.timedelta(minutes=config.RUN_BUDGET_MINUTES):
            return True
        print(f"Time budget of {config.RUN_BUDGET_MINUTES} min used up; the rest waits for tomorrow.")
        return False

    posted = 0
    # 1) Mission folders named "C1 M1 Name", if Ahsan ever makes them.
    folders, problems = g.mission_folders()
    for folder_name, reason in problems.items():
        if st["skipped"].get(folder_name) != reason:
            print(f"SKIPPED folder '{folder_name}': {reason}")
            st["skipped"][folder_name] = reason
    todo = [f for f in folders if mission_key(f["chapter"], f["mission"]) not in st["missions"]]
    for folder in todo[: config.MISSIONS_PER_RUN]:
        if not time_left():
            break
        process_folder(g, st, folder)
        state_mod.save(config.STATE_FILE, st)
        posted += 1
    # 2) Loose recordings dropped straight into the Inbox.
    while posted < config.MISSIONS_PER_RUN and time_left():
        if not process_loose(DriveSource(g), g, st):
            break
        state_mod.save(config.STATE_FILE, st)
        posted += 1
    # 3) Short clips (trophy videos and the like) become Shorts in the stock too.
    clips = process_clips(DriveSource(g), g, st, config.CLIP_SHORTS_PER_DAY) if time_left() else 0
    # 3b) Side activities (robberies, gang fights from a finished save): Shorts only.
    try:
        clips += process_side(g, st, config.SIDE_FILES_PER_RUN) if time_left() else 0
    except Exception as exc:
        print("  side activities skipped this run:", exc)
    if not posted and not clips:
        print("Inbox has no new recording ready. No new videos made today.")
    state_mod.save(config.STATE_FILE, st)
    # 4) Free Drive space: keep the end of the newest video's sound, then delete raw files
    #    whose video is safely up.
    ensure_tail(g, st)
    state_mod.save(config.STATE_FILE, st)
    checks = g.check_videos(sorted({e["id"] for e in st["queue"]} |
                                   {r["video"] for r in (st.get("raw") or {}).values() if r.get("video")}))
    cleanup.cleanup_raw(g, st, checks)
    state_mod.save(config.STATE_FILE, st)
    # 5) Stock count after today's work: how many days of videos are banked.
    stock = count_stock(st, checks)
    stock.update(inbox_left(g, st))
    stock.update(cleanup.counts(st))
    try:
        stock["drive"] = g.storage()
    except Exception as exc:
        print("  Drive space not read:", exc)
    write_stock(g, st, stock)
    state_mod.save(config.STATE_FILE, st)


SUB_NAMES = {"ar": "العربية", "ur": "اردو"}


def _hash(obj):
    return hashlib.sha1(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def refresh_texts(g, st):
    """Bring every uploaded full mission, playlist and the channel text up to date with
    state/labels.json, state/subs/ and texts.py. Only changed things are sent to YouTube."""
    by_part = {info.get("part"): key for key, info in st["missions"].items()}
    vlabels, mlabels = load_labels("videos"), load_labels("missions")
    for key, info in sorted(st["missions"].items(), key=lambda kv: kv[1].get("part") or 0):
        vid = info.get("video_id")
        if not vid:
            continue
        lab = dict(mlabels.get(str(info.get("mission")), {}) if info.get("mission") else {})
        lab.update(vlabels.get(vid, {}))
        n = info.get("part")
        m = lab.get("mission") or info.get("mission")
        c = lab.get("chapter") or info.get("chapter")
        name = lab.get("name") or info.get("name") or ""
        # English subtitles kept for translation (Part 1 was made before this existed).
        en_srt = os.path.join(config.SUBS_DIR, f"{vid}.en.srt")
        langs = info.get("caption_langs")
        if langs is None or ("en" in langs and not os.path.exists(en_srt)):
            try:
                found = g.caption_langs(vid)
                langs = info["caption_langs"] = sorted(found)
                if not os.path.exists(en_srt) and "en" in found:
                    os.makedirs(config.SUBS_DIR, exist_ok=True)
                    g.download_caption(found["en"], en_srt)
            except Exception as exc:
                print(f"  {key}: subtitles not read:", exc)
                langs = info.get("caption_langs") or []
        for lang in ("ar", "ur"):
            srt = os.path.join(config.SUBS_DIR, f"{vid}.{lang}.srt")
            if lang not in langs and os.path.exists(srt):
                try:
                    g.add_captions(vid, srt, lang=lang, name=SUB_NAMES[lang])
                    langs = info["caption_langs"] = sorted(set(langs) | {lang})
                    print(f"  {key}: {SUB_NAMES[lang]} subtitles added")
                except Exception as exc:
                    print(f"  {key}: {lang} subtitles not added:", exc)
        subs_ok = {"ar", "ur"} <= set(langs)
        links = {}
        prev = st["missions"].get(by_part.get((n or 0) - 1), {})
        if prev.get("video_id"):
            links["prev"] = "https://youtu.be/" + prev["video_id"]
        links.update({k: v for k, v in video_links(st, c).items() if k != "prev"})
        summary = lab.get("summary") or {}
        opener = info.get("opener", (n or 1) - 1)
        titles = {lang: texts.mission_title(lang, n, c, m, name, subs=subs_ok) for lang in texts.LANGS}
        descs = {lang: texts.mission_description(lang, opener, n, c, m, name, links,
                                                 summary=summary.get(lang),
                                                 chapters=lab.get("chapters"), subs=subs_ok)
                 for lang in texts.LANGS}
        h = _hash([titles, descs, texts.TAGS])
        if info.get("text_hash") != h:
            g.update_texts(vid, titles, descs)
            was_chapter = info.get("chapter")
            info.update({"text_hash": h, "name": name, "mission": m, "chapter": c})
            print(f"  {key}: title and description updated -> {titles['en']}")
            if c and c != was_chapter:  # newly labelled: put it in its chapter playlist
                g.add_to_playlist(g.playlist(st, f"chapter-{c}", "chapter", c), vid)
    # Playlist titles and the channel text follow texts.py.
    hashes = st.setdefault("text_hashes", {})
    for pkey, pid in st["playlists"].items():
        kind, c = (("chapter", int(pkey.split("-")[1])) if pkey.startswith("chapter-")
                   else (pkey, None))
        if kind not in texts.PLAYLISTS:
            continue
        h = _hash([texts.playlist_title(kind, lang, c) for lang in texts.LANGS])
        if hashes.get(pkey) != h:
            g.update_playlist(pid, kind, c)
            hashes[pkey] = h
            print(f"  playlist {pkey} renamed")
    h = _hash([texts.CHANNEL_DESCRIPTION, texts.CHANNEL_KEYWORDS])
    if hashes.get("channel") != h:
        g.setup_channel()
        hashes["channel"] = h
        print("  channel description updated")


def ensure_tail(g, st):
    """The end of the newest full video's sound must be saved before its raw files go.
    Part 1 was made before tails existed, so it gets its tail from its last raw file."""
    cleanup.backfill(st)  # Part 1's raw files are listed only once the registry exists
    key = st.get("last_mission_key")
    if not key or st.get("tail_key") == key or st.get("tail_given_up") == key:
        return
    raws = sorted((r["seq"], fid) for fid, r in (st.get("raw") or {}).items()
                  if r.get("key") == key and not r.get("deleted"))
    if not raws:
        st["tail_given_up"] = key
        return
    from . import overlap
    work = os.path.join(config.WORK_DIR, "tail")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    try:
        src = g.download(raws[-1][1], os.path.join(work, "last.mp4"))
        keep_tail(st, key, overlap.save_tail(src, os.path.join(work, "tail.wav")))
        print(f"  saved the end of {key}'s sound (to spot a repeat at the start of the next video)")
    except Exception as exc:
        print(f"  could not save the end of {key}'s sound: {exc}")
        st["tail_given_up"] = key
    shutil.rmtree(work, ignore_errors=True)


def keep_tail(st, key, wav):
    """Keep only the newest video's tail in the repo (state/tails/<key>.wav)."""
    os.makedirs(config.TAILS_DIR, exist_ok=True)
    for old in glob.glob(os.path.join(config.TAILS_DIR, "*.wav")):
        os.remove(old)
    shutil.copy(wav, os.path.join(config.TAILS_DIR, f"{key}.wav"))
    st["tail_key"] = key


def trim_repeat(st, joined, work):
    """Cut the start of a new video where it repeats the end of the last one."""
    key = st.get("tail_key")
    tail = os.path.join(config.TAILS_DIR, f"{key}.wav") if key else None
    if not tail or not os.path.exists(tail):
        return joined, 0.0
    from . import overlap
    try:
        cut = overlap.find_overlap(tail, joined)
    except Exception as exc:
        print("  overlap check skipped:", exc)
        return joined, 0.0
    if not cut or cut > media.duration(joined) - 60:
        print("  no repeat of the last video found at the start; keeping it whole")
        return joined, 0.0
    print(f"  the first {cut:.0f} s repeat the end of {key}: cutting them")
    out = media.trim(joined, cut, None, os.path.join(work, "video-norepeat.mp4"))
    return out, cut


def process_folder(g, st, folder):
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
    publish(g, st, joined, work, key, c, m, name)
    g.move_to_processed(folder["id"])
    shutil.rmtree(work, ignore_errors=True)


# ---------- Loose recordings ----------

class DriveSource:
    def __init__(self, g):
        self.g = g

    def files(self):
        files, ready = self.g.loose_files()
        cutoff = dt.datetime.fromisoformat(config.RECUT_BEFORE)
        held = [f for f in files if f["recorded"] < cutoff]
        if held:
            print(f"  {len(held)} recording(s) from before Part 2 kept aside for the Prologue re-cut")
        return mark_runs([f for f in files if f["recorded"] >= cutoff]), ready

    def fetch(self, f, dest):
        return self.g.download(f["id"], dest)

    def done(self, f):
        self.g.move_to_processed(f["id"])


class LocalSource:
    """dry-run: loose files in a local folder, oldest recording first."""
    def __init__(self, folder):
        self.folder = folder

    def files(self):
        from .names import VIDEO_EXT, recorded_at
        out = []
        for p in glob.glob(os.path.join(self.folder, "*")):
            if p.lower().endswith(VIDEO_EXT):
                mtime = dt.datetime.fromtimestamp(os.path.getmtime(p), dt.timezone.utc).isoformat()
                out.append({"id": os.path.abspath(p), "name": os.path.basename(p),
                            "recorded": recorded_at(os.path.basename(p), mtime),
                            "duration": media.duration(p)})
        out.sort(key=lambda x: (x["recorded"], x["name"]))
        return mark_runs(out), True

    def fetch(self, f, dest):
        shutil.copy(f["id"], dest)
        return dest

    def done(self, f):
        print("  (dry-run) would move to Processed:", f["name"])


def is_clip(f):
    """A short clip such as a PS5 trophy video (length known from Drive)."""
    if f.get("in_long_run"):
        return False
    return f.get("duration") is not None and f["duration"] <= config.CLIP_MAX_SECONDS


def mark_runs(files):
    """Group files saved close together into "runs" and decide how each run is posted.

    A run is files where each starts at most RUN_GAP_MINUTES after the one before it ended
    (PS5 times in the names, or upload times). If a run adds up to more than
    RUN_LONG_SECONDS it is footage, joined in order, even where one piece is short enough to
    look like a trophy clip. If it is also MAX_VIDEO_MINUTES or less, it is one whole video
    (key "trimmed_set"): nothing is cut mid-mission and nothing waits for more footage.
    This covers intro pieces of 3 minutes and a long recording trimmed into two halves.
    Longer runs are split at the "Mission passed" screen. A lone trophy clip stays a Short.
    """
    order = sorted(files, key=lambda f: (f["recorded"], f["name"]))
    run = []

    def length(f):
        # Drive often has no length yet for a big WebM; guess it from the size (PS5 1080p60
        # is about 15 Mbit/s). The guess only groups files; real lengths are measured later.
        if f.get("duration") is not None:
            return f["duration"]
        size = int(f.get("size") or 0)
        return size * 8 / 15e6 if size > 300 * 1024 ** 2 else None

    def close(run):
        total = sum(length(f) or 0 for f in run)
        if total <= config.RUN_LONG_SECONDS:
            return
        known = all(length(f) is not None for f in run)
        for f in run:
            if len(run) > 1:
                f["in_long_run"] = True
            if known and total <= config.MAX_VIDEO_MINUTES * 60:
                f["trimmed_set"] = run[0]["id"]

    gap = dt.timedelta(minutes=config.RUN_GAP_MINUTES)
    run_end = None
    for f in order:
        if run and f["recorded"] - run_end > gap:
            close(run)
            run = []
        run.append(f)
        end = f["recorded"] + dt.timedelta(seconds=length(f) or 0)
        run_end = end if run_end is None or len(run) == 1 else max(run_end, end)
    if run:
        close(run)
    return files


def process_clips(src, g, st, limit, dry_out=None):
    """Turn short clips into Shorts of their own. Returns how many were posted."""
    files, ready = src.files()
    done_ids = st.setdefault("clips", {})
    for f in [f for f in files if f["id"] in done_ids]:
        src.done(f)
    clips = [f for f in files if is_clip(f) and f["id"] not in done_ids]
    if not clips or not ready or limit <= 0:
        return 0
    work = os.path.join(dry_out or config.WORK_DIR, "clips")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    posted = 0
    slots = list(config.SHORT_TIMES)
    for f in clips[:limit]:
        ext = os.path.splitext(f["name"])[1].lower()
        path = src.fetch(f, os.path.join(work, f"clip{posted}{ext}"))
        from . import markers
        menus = markers.menu_spans(path)
        if menus:
            print(f"  cutting the pause menu out: {[(round(a, 1), round(b, 1)) for a, b in menus]}")
            path = media.cut_out(path, menus, os.path.join(work, f"clean{posted}.mp4")) or path
        hook = texts.HOOKS[st["hook_index"] % len(texts.HOOKS)]
        mo = choose_moments(path, 1, label="clip-" + f["name"])
        mo = mo[0] if mo else {"start": None, "length": None, "peak": 0}
        short = media.cut_short(path, mo["peak"], hook["en"],
                                os.path.join(work, f"short{posted}.mp4"),
                                start=mo["start"], length=mo["length"])
        titles = {lang: texts.short_title(lang, hook) for lang in texts.LANGS}
        full = st["playlists"].get("full")
        url = "https://www.youtube.com/playlist?list=" + full if full else None
        descs = {lang: texts.clip_description(lang, url) for lang in texts.LANGS}
        if dry_out:
            keep = os.path.join(dry_out, "clip-shorts")
            os.makedirs(keep, exist_ok=True)
            out = os.path.join(keep, f"{os.path.splitext(f['name'])[0]}-short.mp4")
            shutil.copy(short, out)
            print("  clip Short:", out, titles["en"])
            sid = "dry-run"
        else:
            sid = g.upload_video(short, titles, descs, is_short=True)
            enqueue(st, sid, "short", slots[posted % len(slots)], "clip:" + f["name"])
            shorts_pl = g.playlist(st, "shorts", "shorts")
            g.add_to_playlist(shorts_pl, sid)
        done_ids[f["id"]] = sid
        if not dry_out:
            cleanup.register_raw(st, f, sid, "clip")
        st["hook_index"] = (st["hook_index"] + 1) % len(texts.HOOKS)
        src.done(f)
        posted += 1
        print(f"Done clip {f['name']} -> Short {sid}")
    shutil.rmtree(work, ignore_errors=True)
    return posted


def process_loose(src, g, st, dry_out=None):
    """Post the next video from loose recordings. Returns True if one was posted."""
    from . import markers
    files, ready = src.files()
    used = set(st.get("used_files") or [])
    for f in [f for f in files if f["id"] in used]:
        src.done(f)  # posted earlier but not moved yet
    files = [f for f in files if f["id"] not in used and not is_clip(f)]
    if not files:
        return False
    if not ready:
        print("New recordings are still arriving; waiting until they finish.")
        return False
    cur = st.get("cursor") or {}
    idx = next((i for i, f in enumerate(files) if f["id"] == cur.get("file_id")), 0)
    offset = float(cur.get("offset", 0)) if idx < len(files) and files[idx]["id"] == cur.get("file_id") else 0.0

    work = os.path.join(dry_out or config.WORK_DIR, "loose")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    pieces = []          # dicts: i, path, start, end, dur
    total = 0.0
    found_end = False
    seen = []            # mission names shown at the start of this video
    # A trimmed set (pieces of up to 3 minutes saved together) is one video of its own.
    set_id = files[idx].get("trimmed_set") if idx < len(files) else None
    last_i = len(files) - 1
    if set_id:
        last_i = max(i for i, f in enumerate(files) if f.get("trimmed_set") == set_id)
        print(f"  pieces {idx + 1}-{last_i + 1} belong together: one whole video, not cut mid-mission")
    for i in range(idx, last_i + 1):
        f = files[i]
        ext = os.path.splitext(f["name"])[1].lower()
        path = src.fetch(f, os.path.join(work, f"rec{i:03}{ext}"))
        dur = media.duration(path)
        start = offset if i == idx else 0.0
        print(f"  {f['name']}: {round(dur / 60, 1)} min, {round(int(f.get('size') or 0) / 1024 ** 3, 2)} GB, "
              f"from minute {round(start / 60)}")
        # A whole set is never split. Elsewhere the video ends where the next mission starts
        # (its name shows in the corner; a chapter card before it) or at a mission-passed
        # screen. A mark in the first minute is this video's own start, not its end.
        own = start + 60 if i == idx else -1   # only the video's first minute is its own start
        if set_id:
            cuts = []
        else:
            starts = markers.mission_starts(path, start)
            seen += [s_ for s_ in starts if s_["seen"] <= own]
            cuts = sorted([t + config.END_PAD_SECONDS for t in markers.mission_ends(path, start)] +
                          [s_["cut"] for s_ in starts if s_["seen"] > own])
            cuts = [t for t in cuts if t > max(own, start)]
        if cuts and cuts[0] <= start + 1 and pieces:
            found_end = True     # the next mission starts with this file: the video is done
            print("  the next mission starts with this recording")
            break
        if cuts:
            end = min(cuts[0], dur)
            pieces.append({"i": i, "path": path, "start": start, "end": end, "dur": dur})
            total += end - start
            found_end = True
            print(f"  mission end found at minute {round(end / 60, 1)}")
            break
        pieces.append({"i": i, "path": path, "start": start, "end": dur, "dur": dur})
        total += dur - start
        if total >= config.MAX_VIDEO_MINUTES * 60:
            break

    if not found_end and total < config.MAX_VIDEO_MINUTES * 60 and not set_id:
        newest = max(f["recorded"] for f in files)
        age = dt.datetime.now(dt.timezone.utc) - newest
        if age < dt.timedelta(days=config.HOLD_UNFINISHED_DAYS) and not dry_out:
            print(f"The last {round(total / 60)} min look like an unfinished mission; "
                  "waiting for the next recording to finish it.")
            shutil.rmtree(work, ignore_errors=True)
            return False
        if total < config.MIN_TAIL_SECONDS:
            print("Only a few seconds left over; nothing worth posting.")
            for p in pieces:
                src.done(files[p["i"]])
                st["used_files"] = (st.get("used_files") or []) + [files[p["i"]]["id"]]
            st["cursor"] = None
            shutil.rmtree(work, ignore_errors=True)
            return False

    if not found_end and total >= config.MAX_VIDEO_MINUTES * 60:
        # No end screen in a long stretch: cut at a calm moment so nothing waits forever.
        stream_cut = None
        acc = 0.0
        lo, hi = config.MIN_VIDEO_MINUTES * 60, config.MAX_VIDEO_MINUTES * 60
        for p in pieces:
            length = p["end"] - p["start"]
            if acc + length >= lo:
                a = max(lo - acc, 0) + p["start"]
                b = min(hi - acc, length) + p["start"]
                if b > a:
                    stream_cut = (p, markers.quiet_cut(p["path"], a, b))
                    break
            acc += length
        if stream_cut:
            p, cut_at = stream_cut
            k = pieces.index(p)
            pieces = pieces[: k + 1]
            p["end"] = cut_at
        note(st, f"Part {st['next_part']}: no mission-end screen found; cut at a calm moment. "
                 "Check the end-screen words on this recording.")

    # Cut and join the footage for this video.
    clips = []
    for n_, p in enumerate(pieces):
        whole = p["start"] < 1 and p["end"] >= p["dur"] - 1
        if whole:
            clips.append(p["path"])
        else:
            ext = os.path.splitext(p["path"])[1]
            clips.append(media.trim(p["path"], p["start"], p["end"], os.path.join(work, f"clip{n_:02}{ext}")))
    joined = media.join_parts(clips, os.path.join(work, "video.mp4"))
    menus = markers.menu_spans(joined, step=2.0)
    if menus:
        print(f"  cutting the pause menu out in {len(menus)} place(s)")
        joined = media.cut_out(joined, menus, os.path.join(work, "video-clean.mp4"), precise=False) or joined
    if offset == 0:  # a fresh recording may start with a minute or two of the last video
        joined, cut = trim_repeat(st, joined, work)
        if cut:
            note(st, f"Part {st['next_part']}: cut {cut:.0f} s at the start that repeated the last video.")
    from . import overlap
    tail_wav = overlap.save_tail(joined, os.path.join(work, "tail.wav"))

    labels = load_labels()
    c = m = None
    name = ""
    screen = seen[0] if seen else None
    if found_end:
        m = st["mission_count"] + 1
        lab = labels.get(str(m), {})
        c, name = lab.get("chapter"), lab.get("name", "")
        if screen and config.USE_SCREEN_NAMES and not lab.get("name"):
            c, name = screen["chapter"], screen["name"]
    key = f"P{st['next_part']}"

    last = pieces[-1]
    consumed = [files[p["i"]] for p in pieces[:-1]]
    if last["end"] >= last["dur"] - 5:
        consumed.append(files[last["i"]])
        nxt = files[last["i"] + 1] if last["i"] + 1 < len(files) else None
        new_cursor = {"file_id": nxt["id"], "name": nxt["name"], "offset": 0} if nxt else None
    else:
        f = files[last["i"]]
        new_cursor = {"file_id": f["id"], "name": f["name"], "offset": round(last["end"], 2)}

    def after_full_upload(s):
        if found_end:
            s["mission_count"] = m
        keep_tail(s, key, tail_wav)
        vid = (s["missions"].get(key) or {}).get("video_id")
        for f in consumed:
            cleanup.register_raw(s, f, vid, key)
        s["cursor"] = new_cursor
        s["used_files"] = (s.get("used_files") or []) + [f["id"] for f in consumed]
        if screen and key in s["missions"]:
            s["missions"][key]["screen_name"] = [screen["chapter"], screen["name"]]
        if found_end and not name:
            note(s, f"Mission {m} has no name yet (Part {s['next_part'] - 1})"
                    + (f"; the screen says '{screen['name']}'." if screen else "."))

    print(f"== {key}: {round(total / 60)} min, mission {m or '?'}")
    if dry_out:
        write_dry_run(st, joined, work, key, c, m, name, dry_out)
        after_full_upload(st)
    else:
        publish(g, st, joined, work, key, c, m, name, after_full_upload)
    for f in consumed:
        src.done(f)
    shutil.rmtree(work, ignore_errors=True)
    return True


def write_dry_run(st, joined, work, key, c, m, name, out_dir):
    n = st["next_part"]
    pkg = build_package(joined, work, n, c, m, name, st)
    keep = os.path.join(out_dir, key)
    shutil.rmtree(keep, ignore_errors=True)
    os.makedirs(keep)
    for item in [joined, pkg["thumbnail"], pkg["srt"]] + [s["path"] for s in pkg["shorts"]]:
        if item and os.path.exists(item):
            shutil.copy(item, keep)
    links = video_links(st, c)
    meta = {
        "full": {"titles": pkg["titles"],
                 "descriptions": {lang: texts.mission_description(lang, st["opener_index"], n, c, m, name, links)
                                  for lang in texts.LANGS},
                 "publish_at": next_slot(config.FULL_MISSION_TIME).isoformat(),
                 "length_seconds": round(media.duration(joined))},
        "shorts": [{"file": os.path.basename(s["path"]), "peak_second": s["peak"],
                    "titles": {lang: texts.short_title(lang, s["hook"]) for lang in texts.LANGS},
                    "descriptions": {lang: texts.short_description(lang, "https://youtu.be/<full>", n, c, m, name)
                                     for lang in texts.LANGS}}
                   for s in pkg["shorts"]],
        "subtitles": bool(pkg["srt"]),
    }
    with open(os.path.join(keep, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(json.dumps(meta["full"]["titles"], ensure_ascii=False))
    st["missions"][key] = {"part": n, "chapter": c, "mission": m, "name": name, "dry_run": True}
    st["next_part"] += 1
    st["opener_index"] += 1
    st["hook_index"] = (st["hook_index"] + len(pkg["shorts"])) % len(texts.HOOKS)
    st["last_mission_key"] = key


def dry_run(local_dir, out_dir):
    """Test without Google. A folder named 'C1 M1 Name' is one mission; any other folder
    holds loose recordings, cut into videos the same way the daily job does."""
    from .names import NAME_RE
    os.makedirs(out_dir, exist_ok=True)
    state_path = os.path.join(out_dir, "state.json")
    st = state_mod.load(state_path)
    folder = os.path.basename(os.path.normpath(local_dir))
    match = NAME_RE.match(folder)
    if match:
        c, m, name = int(match.group(1)), int(match.group(2)), match.group(3).strip()
        work = os.path.join(out_dir, "work")
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work)
        src = LocalSource(local_dir)
        parts = [src.fetch(f, os.path.join(work, f"part{i:02}{os.path.splitext(f['name'])[1].lower()}"))
                 for i, f in enumerate(src.files()[0])]
        joined = media.join_parts(parts, os.path.join(work, "mission.mp4"))
        write_dry_run(st, joined, work, mission_key(c, m), c, m, name, out_dir)
        shutil.rmtree(work, ignore_errors=True)
    else:
        src = LocalSource(local_dir)
        while process_loose(src, None, st, dry_out=out_dir):
            state_mod.save(state_path, st)
        process_clips(src, None, st, 99, dry_out=out_dir)
    state_mod.save(state_path, st)


def process_side(g, st, limit):
    """Recordings in "Side activities" become Shorts only. Returns how many files were done."""
    folder = g.side_folder(st)
    files, ready = g.loose_files(folder)
    done = st.setdefault("side_done", {})
    for f in [f for f in files if f["id"] in done]:
        g.move_to_processed(f["id"], folder)
    todo = [f for f in files if f["id"] not in done]
    if not todo:
        return 0
    if not ready:
        print("Side-activity recordings are still arriving; waiting until they finish.")
        return 0
    from . import markers
    work = os.path.join(config.WORK_DIR, "side")
    count = 0
    slots = [config.SHORT_1_TIME, config.SHORT_2_TIME]
    shorts_pl = g.playlist(st, "shorts", "shorts")
    full = st["playlists"].get("full")
    url = "https://www.youtube.com/playlist?list=" + full if full else None
    for f in todo[:limit]:
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work)
        ext = os.path.splitext(f["name"])[1].lower()
        path = g.download(f["id"], os.path.join(work, f"side{ext}"))
        menus = markers.menu_spans(path, step=2.0)
        if menus:
            print(f"  cutting the pause menu out in {len(menus)} place(s)")
            path = media.cut_out(path, menus, os.path.join(work, "side-clean.mp4"), precise=False) or path
        dur = media.duration(path)
        n = max(1, min(config.SIDE_MAX_SHORTS_PER_FILE, round(dur / config.SIDE_SECONDS_PER_SHORT)))
        print(f"== side activity {f['name']}: {round(dur / 60, 1)} min -> {n} Short(s)")
        ids = done.setdefault(f["id"], [])  # saved as it goes: a crash never posts twice
        picks = choose_moments(path, n, label="side-" + f["name"])
        for i, mo in enumerate(picks[len(ids):], start=len(ids)):
            hook = texts.HOOKS[st["hook_index"] % len(texts.HOOKS)]
            short = media.cut_short(path, mo["peak"], hook["en"], os.path.join(work, f"short{i}.mp4"),
                                    start=mo["start"], length=mo["length"])
            titles = {lang: texts.short_title(lang, hook) for lang in texts.LANGS}
            descs = {lang: texts.clip_description(lang, url) for lang in texts.LANGS}
            sid = g.upload_video(short, titles, descs, is_short=True)
            enqueue(st, sid, "short", slots[i % len(slots)], "side:" + f["name"])
            g.add_to_playlist(shorts_pl, sid)
            st["hook_index"] = (st["hook_index"] + 1) % len(texts.HOOKS)
            ids.append(sid)
            state_mod.save(config.STATE_FILE, st)
        if ids:
            cleanup.register_raw(st, f, ids[-1], "side")
        g.move_to_processed(f["id"], folder)
        state_mod.save(config.STATE_FILE, st)
        count += 1
        print(f"Done side activity {f['name']} -> Shorts {ids}")
    shutil.rmtree(work, ignore_errors=True)
    return count


def _out(cmd):
    import subprocess
    r = subprocess.run(cmd, capture_output=True, text=True)
    return (r.stdout or "") + (r.stderr or "")


def probe():
    """Look at every loose Inbox file without posting anything: length, picture size,
    whether it decodes, the time read from its name, how the robot would group it, and
    a sheet of 8 frames. Pictures and a text report go to 'Robot checks' in Drive."""
    from .google_api import Google
    g = Google()
    st = state_mod.load(config.STATE_FILE)
    files, ready = DriveSource(g).files()
    work = os.path.join(config.WORK_DIR, "probe")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    stamp = dt.datetime.now(TZ).strftime("%Y%m%d-%H%M")
    lines = [f"Inbox probe {stamp} Riyadh. Inbox quiet for 30 min: {ready}", ""]
    for i, f in enumerate(files):
        ext = os.path.splitext(f["name"])[1].lower()
        path = g.download(f["id"], os.path.join(work, f"f{i}{ext}"))
        info = _out(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration",
                          "-of", "compact", path])
        try:
            dur = media.duration(path)
        except Exception as exc:
            dur = 0.0
            lines.append(f"   (length not readable: {exc})")
        check = _out(["ffmpeg", "-v", "error", "-xerror", "-i", path, "-t", "600", "-f", "null", "-"])
        kind = ("clip -> its own Short" if is_clip(f) else
                f"footage, joined set {f['trimmed_set'][:6]}" if f.get("trimmed_set") else
                "footage (long run)" if f.get("in_long_run") else "footage")
        lines += [f"{i}. {f['name']}",
                  f"   length {dur:.1f} s (Drive says {f.get('duration')}), recorded {f['recorded']:%Y-%m-%d %H:%M:%S %Z}",
                  f"   {info.strip()}",
                  f"   decode check: {'ok' if not check.strip() else check.strip()[:300]}",
                  f"   robot sees it as: {kind}", ""]
        sheet = os.path.join(work, f"probe-{stamp}-{i}.jpg")
        step = max(dur / 8, 1)
        _out(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf",
                   f"fps=1/{step:.3f},scale=480:-2,tile=4x2", "-frames:v", "1", sheet])
        if os.path.exists(sheet):
            g.put_check_file(st, sheet, "image/jpeg")
        os.remove(path)
    report = os.path.join(work, f"probe-{stamp}.txt")
    with open(report, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    g.put_check_file(st, report, "text/plain")
    state_mod.save(config.STATE_FILE, st)


def _table(report):
    cols = [h["name"] for h in report.get("columnHeaders", [])]
    out = ["| " + " | ".join(cols) + " |", "|" + " --- |" * len(cols)]
    for row in report.get("rows", []):
        out.append("| " + " | ".join(str(v) for v in row) + " |")
    return out


def weekly():
    """Monday numbers only (no advice): per video, traffic sources, countries, YPP progress."""
    if not config.GOOGLE_REFRESH_TOKEN:
        print("Google keys are not in GitHub Secrets yet (see SETUP.md).")
        return
    from .google_api import Google
    report, totals, extra = Google().weekly_numbers()
    today = dt.date.today().isoformat()
    os.makedirs("reports", exist_ok=True)
    lines = [f"# Weekly numbers {today}", "", "## Videos, last 7 days", ""] + _table(report)
    for name, rep in extra.items():
        lines += ["", f"## {name}, last 7 days", ""] + _table(rep)
    t = (totals.get("rows") or [[0, 0, 0]])[0]
    lines += ["", f"Last 12 months: {round(t[0] / 60)} watch hours (goal 4,000), "
                  f"net subscribers {t[1] - t[2]} (goal 1,000).",
              "Impressions and click-through rate: read them in YouTube Studio (not in the API)."]
    path = f"reports/weekly-{today}.md"
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["daily", "process", "look", "dry-run", "setup-channel",
                                        "weekly", "probe", "banner"])
    ap.add_argument("--local", help="dry-run: a folder of loose recordings, or one named 'C1 M1 Name'")
    ap.add_argument("--out", default="dry-run-output")
    args = ap.parse_args()
    if args.command == "daily":
        daily()
    elif args.command == "process":
        daily(release=False)
    elif args.command == "look":
        from .look import look
        look()
    elif args.command == "dry-run":
        if not args.local:
            raise SystemExit("--local is required for dry-run")
        dry_run(args.local, args.out)
    elif args.command == "setup-channel":
        from .google_api import Google
        g = Google()
        print("Channel set up:", g.setup_channel())
        en, loc = g.channel_text()
        print("English description now:", en[:120], "...")
        for lang, d in loc.items():
            print(f"{lang} description now:", d[:160], "...")
    elif args.command == "weekly":
        weekly()
    elif args.command == "probe":
        probe()
    elif args.command == "banner":
        from .google_api import Google
        url, now = Google().set_banner("assets/channel-banner.png")
        print("Banner uploaded:", url)
        print("Channel banner now:", now)


if __name__ == "__main__":
    main()
