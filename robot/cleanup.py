"""Free Drive space: raw recordings are deleted for good once their video is safely up.

Ahsan's Drive is 15 GB and one hour of PS5 footage is about 7 GB, so raw files can't pile
up. He keeps the originals on his laptop (his choice, Dec 13). A raw file is deleted only when
the video made from it is on YouTube, processed, not blocked or rejected, and at least
RAW_DELETE_AFTER_HOURS old (so Content ID has scanned it). The newest full video's files
also wait until the end of its sound is saved (state/tails), used to spot a repeat."""
import datetime as dt

from . import config


def register_raw(st, f, video_id, key):
    raw = st.setdefault("raw", {})
    if f["id"] in raw:
        return
    st["raw_seq"] = st.get("raw_seq", 0) + 1
    raw[f["id"]] = {"name": f.get("name"), "video": video_id, "key": key, "seq": st["raw_seq"],
                    "size_gb": round(int(f.get("size") or 0) / 1024 ** 3, 2),
                    "registered": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}


def backfill(st):
    """Files posted before this registry existed (Part 1 and the first clip Shorts)."""
    if "raw" in st:
        return
    st["raw"] = {}
    loose = [k for k, m in st.get("missions", {}).items() if k.startswith("P")]
    if len(loose) == 1:     # every used loose file so far belongs to that one video
        key = loose[0]
        for fid in st.get("used_files") or []:
            register_raw(st, {"id": fid}, st["missions"][key]["video_id"], key)
    for fid, sid in (st.get("clips") or {}).items():
        if sid and sid != "dry-run":
            register_raw(st, {"id": fid}, sid, "clip")


def _tail_ready(st, key):
    return key != st.get("last_mission_key") or st.get("tail_key") == key or \
        st.get("tail_given_up") == key


def cleanup_raw(g, st, checks=None, now=None):
    """Delete raw files whose video is safely up. Returns how many were deleted."""
    backfill(st)
    if not config.DELETE_RAW:
        return 0
    now = now or dt.datetime.now(dt.timezone.utc)
    todo = {fid: r for fid, r in st["raw"].items() if not r.get("deleted") and r.get("video")}
    if not todo:
        return 0
    queue = {e["id"]: e for e in st.get("queue") or []}
    if checks is None:
        checks = g.check_videos(sorted({r["video"] for r in todo.values()}))
    deleted = 0
    for fid, r in sorted(todo.items(), key=lambda x: x[1]["seq"]):
        if r.get("keep"):      # still needed (e.g. a planned re-cut)
            continue
        e = queue.get(r["video"])
        if not e or e.get("state") == "held":
            continue
        if checks.get(r["video"], ("wait",))[0] != "ok":
            continue
        age = now - dt.datetime.fromisoformat(e["uploaded"])
        if age < dt.timedelta(hours=config.RAW_DELETE_AFTER_HOURS):
            continue
        if r.get("key", "").startswith("P") and not _tail_ready(st, r["key"]):
            continue
        if g.delete_file(fid):
            r["deleted"] = now.isoformat(timespec="seconds")
            deleted += 1
            print(f"  deleted raw file {r.get('name') or fid} from Drive (video {r['video']} is safely up)")
    return deleted


def counts(st):
    raw = st.get("raw") or {}
    return {"raw_deleted_total": sum(1 for r in raw.values() if r.get("deleted")),
            "raw_waiting": sum(1 for r in raw.values() if not r.get("deleted") and r.get("video"))}
