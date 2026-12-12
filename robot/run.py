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


def top_line(n, c, m):
    if c and m:
        return f"CHAPTER {c} · MISSION {m}"
    if m:
        return f"MISSION {m}"
    return f"PART {n}"


def load_labels():
    """state/labels.json: names Claude adds once Ahsan says them, by mission number.

    {"missions": {"3": {"chapter": 1, "name": "Welcome to Vice City"}}}"""
    try:
        with open(config.LABELS_FILE, encoding="utf-8") as f:
            return json.load(f).get("missions", {})
    except (OSError, ValueError):
        return {}


def note(st, text):
    stamp = dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    print("NOTE:", text)
    st["notes"] = (st.get("notes") or [])[-30:] + [f"{stamp} {text}"]


def build_package(joined, work, n, c, m, name, st):
    """Everything except uploading: Shorts, thumbnail, subtitles and all texts."""
    peaks = media.find_peaks(joined)
    shorts = []
    for i, peak in enumerate(peaks):
        hook = texts.HOOKS[(st["hook_index"] + i) % len(texts.HOOKS)]
        path = media.cut_short(joined, peak, hook["en"], os.path.join(work, f"short{i + 1}.mp4"))
        shorts.append({"path": path, "peak": peak, "hook": hook})
    thumb_at = peaks[0] if peaks else media.duration(joined) / 2
    thumb = media.make_thumbnail(joined, thumb_at, top_line(n, c, m), name,
                                 os.path.join(work, "thumbnail.jpg"))
    srt = subs.make_srt(joined, os.path.join(work, "english.srt"))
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
    g.add_to_playlist(full_pl, video_id)
    if chapter_pl:
        g.add_to_playlist(chapter_pl, video_id)
    st["missions"][key] = {"part": n, "chapter": c, "mission": m, "name": name,
                           "video_id": video_id, "shorts": [], "complete": False}
    st["next_part"] += 1
    if after_full_upload:
        after_full_upload(st)
    state_mod.save(config.STATE_FILE, st)

    url = "https://youtu.be/" + video_id
    short_ids = []
    slots = [config.SHORT_1_TIME, config.SHORT_2_TIME]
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


def release_ready(g, st):
    """Give publish times only to private uploads whose copyright check is clear.

    Order matters: a Short that links to a full video waits for that video. At most one
    full video (12 PM) and two Shorts (1 PM, 8 PM) get a publish time per run."""
    queue = st.setdefault("queue", [])
    open_ = [e for e in queue if e["state"] in ("waiting", "held")]
    if not open_:
        return
    now = dt.datetime.now(dt.timezone.utc)
    checks = g.check_videos([e["id"] for e in open_])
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
    if config.PUBLISH_MODE != "schedule":
        print(f"{len([e for e in queue if e['state'] == 'waiting'])} private video(s) waiting; "
              "PUBLISH_MODE is 'private', so none get a publish time.")
        return
    full_left, slots_left = 1, [config.SHORT_1_TIME, config.SHORT_2_TIME]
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


def daily():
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
    # 0) Publish times only for earlier uploads whose copyright check is clear.
    release_ready(g, st)
    state_mod.save(config.STATE_FILE, st)
    posted = 0
    # 1) Mission folders named "C1 M1 Name", if Ahsan ever makes them.
    folders, problems = g.mission_folders()
    for folder_name, reason in problems.items():
        if st["skipped"].get(folder_name) != reason:
            print(f"SKIPPED folder '{folder_name}': {reason}")
            st["skipped"][folder_name] = reason
    todo = [f for f in folders if mission_key(f["chapter"], f["mission"]) not in st["missions"]]
    for folder in todo[: config.MISSIONS_PER_RUN]:
        process_folder(g, st, folder)
        state_mod.save(config.STATE_FILE, st)
        posted += 1
    # 2) Loose recordings dropped straight into the Inbox.
    while posted < config.MISSIONS_PER_RUN:
        if not process_loose(DriveSource(g), g, st):
            break
        state_mod.save(config.STATE_FILE, st)
        posted += 1
    # 3) Short clips (trophy videos and the like) fill the Shorts slots on quiet days.
    clips = 0
    if not posted:
        clips = process_clips(DriveSource(g), g, st, config.CLIP_SHORTS_PER_DAY)
    if not posted and not clips:
        print("Inbox has no new mission ready. Nothing posted today.")
    state_mod.save(config.STATE_FILE, st)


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
        return mark_runs(files), ready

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
    """Mark files saved close together whose lengths add up to a real video.

    The PS5 trims long footage into pieces of up to 3 minutes. Those pieces are
    saved a few minutes apart, so together they form a "run". A run longer than
    RUN_LONG_SECONDS is footage to join in order, even where one piece is short
    enough to look like a trophy clip. A lone trophy clip stays a Short.
    """
    order = sorted(files, key=lambda f: f["recorded"])
    run = []

    def close(run):
        total = sum(f.get("duration") or 0 for f in run)
        if len(run) > 1 and total > config.RUN_LONG_SECONDS:
            trimmed = all(f.get("duration") is not None
                          and f["duration"] <= config.TRIMMED_PIECE_MAX_SECONDS for f in run)
            for f in run:
                f["in_long_run"] = True
                if trimmed:
                    f["trimmed_set"] = run[0]["id"]

    gap = dt.timedelta(minutes=config.RUN_GAP_MINUTES)
    for f in order:
        if run and f["recorded"] - run[-1]["recorded"] > gap:
            close(run)
            run = []
        run.append(f)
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
    slots = [config.SHORT_1_TIME, config.SHORT_2_TIME]
    for f in clips[:limit]:
        ext = os.path.splitext(f["name"])[1].lower()
        path = src.fetch(f, os.path.join(work, f"clip{posted}{ext}"))
        from . import markers
        menus = markers.menu_spans(path)
        if menus:
            print(f"  cutting the pause menu out: {[(round(a, 1), round(b, 1)) for a, b in menus]}")
            path = media.cut_out(path, menus, os.path.join(work, f"clean{posted}.mp4")) or path
        hook = texts.HOOKS[st["hook_index"] % len(texts.HOOKS)]
        peak = media.find_peaks(path, count=1)
        short = media.cut_short(path, peak[0] if peak else 0, hook["en"],
                                os.path.join(work, f"short{posted}.mp4"))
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
    # A trimmed set (pieces of up to 3 minutes saved together) is one video of its own.
    set_id = files[idx].get("trimmed_set") if idx < len(files) else None
    last_i = len(files) - 1
    if set_id:
        last_i = max(i for i, f in enumerate(files) if f.get("trimmed_set") == set_id)
        print(f"  pieces {idx + 1}-{last_i + 1} were trimmed on the PS5: joining them into one video")
    for i in range(idx, last_i + 1):
        f = files[i]
        ext = os.path.splitext(f["name"])[1].lower()
        path = src.fetch(f, os.path.join(work, f"rec{i:03}{ext}"))
        dur = media.duration(path)
        start = offset if i == idx else 0.0
        print(f"  {f['name']}: {round(dur / 60)} min, from minute {round(start / 60)}")
        # Ignore an end screen in the first minute: it belongs to the previous video.
        ends = [t for t in markers.mission_ends(path, start) if t > start + 60]
        if ends:
            end = min(ends[0] + config.END_PAD_SECONDS, dur)
            pieces.append({"i": i, "path": path, "start": start, "end": end, "dur": dur})
            total += end - start
            found_end = True
            print(f"  mission end found at minute {round(ends[0] / 60, 1)}")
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

    labels = load_labels()
    c = m = None
    name = ""
    if found_end:
        m = st["mission_count"] + 1
        lab = labels.get(str(m), {})
        c, name = lab.get("chapter"), lab.get("name", "")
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
        s["cursor"] = new_cursor
        s["used_files"] = (s.get("used_files") or []) + [f["id"] for f in consumed]
        if found_end and not name:
            note(s, f"Mission {m} has no name yet (Part {s['next_part'] - 1}).")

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
    ap.add_argument("--local", help="dry-run: a folder of loose recordings, or one named 'C1 M1 Name'")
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
