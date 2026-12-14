"""Prologue / Chapter 1 re-cut (Dec 14), run by hand from Actions.

Ahsan's call: video 1 is the Prologue only (the intro, the counselor, Lucia's story and her
part, ending on her talk about Jason). Video 2 starts with the CHAPTER I opening (Jason,
Gone Fishing). Today Part 1 is the intro and Part 2 starts with the end of Lucia's part.

  check   : make both videos, upload nothing to YouTube; print the cut points and put
            picture sheets of every cut in "Re-cut check (temporary)" in Robot checks.
  marks   : only find where the missions start in Part 2 (quick test of the robot's eyes).
  scan    : read the screen of Part 2's files once a second (mission names in the bottom
            right corner, big text mid-screen, pink chapter cards) and print what it finds.
  clean   : delete the temporary check folders from Drive.
  publish : upload both private as the new Part 1 and Part 2 and retire the old Part 1/2
            (kept private, taken out of the playlists, never released, not deleted).

The intro recordings are the files in the Inbox recorded before config.RECUT_BEFORE; the
robot keeps them aside. Part 2's raw files are still in Drive (state raw, keep=true)."""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.getcwd())
from PIL import Image, ImageDraw  # noqa: E402

from robot import cleanup, config, markers, media, overlap, run, state as state_mod  # noqa: E402
from robot.google_api import Google  # noqa: E402

MODE = (sys.argv[1] if len(sys.argv) > 1 else "check").strip()
CHAPTER1_FALLBACK = 501.3       # seen by eye in Part 2's first file: the trunk scene starts here
WORK = "recut"


def exact_trim(src, start, end, out):
    """Re-encoded trim: lands exactly on the second, unlike a fast copy."""
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}", "-i", src]
    if end is not None:
        cmd += ["-t", f"{end - start:.2f}"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-r", "60", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", out]
    media.run(cmd)
    return out


def normalise(src, out):
    """Same codec and frame rate for every piece, so the pieces join cleanly."""
    return exact_trim(src, 0, None, out)


def drop_menus(path, out):
    spans = markers.menu_spans(path, step=2.0)
    if spans:
        print(f"  cutting the pause menu out in {len(spans)} place(s)")
        return media.cut_out(path, spans, out, precise=False) or path
    return path


def sheet(path, times, out, label=""):
    tmp = out + ".d"
    os.makedirs(tmp, exist_ok=True)
    tiles = []
    for t in times:
        f = os.path.join(tmp, f"{t:08.2f}.jpg")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(t, 0):.2f}", "-i", path,
                        "-frames:v", "1", "-vf", "scale=384:-2", f], check=False)
        if os.path.exists(f):
            im = Image.open(f).convert("RGB")
            ImageDraw.Draw(im).text((4, 4), f"{label}{t:.1f}s", fill=(255, 255, 0))
            tiles.append(im)
    if not tiles:
        return None
    w, h = tiles[0].size
    cols = 5
    rows = (len(tiles) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * w, rows * h))
    for i, im in enumerate(tiles):
        canvas.paste(im.resize((w, h)), ((i % cols) * w, (i // cols) * h))
    canvas.save(out, quality=82)
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def clean(g, st):
    parent = g.checks_folder(st)
    for name in ("Re-cut check (temporary)", "Title probe (temporary)"):
        for f in g._list(f"'{parent}' in parents and name='{name}' and trashed=false"):
            g.delete_file(f["id"])
            print(f"deleted the Drive folder '{name}'")


def scan_file(path, label):
    """Print every bit of text the screen shows, once a second, and pink-text seconds."""
    import numpy as np
    tmp = os.path.join(WORK, "scan-" + label)
    os.makedirs(tmp, exist_ok=True)
    bands = {"corner": "crop=iw*0.35:ih*0.12:iw*0.65:ih*0.88,scale=iw*3:-2",
             "middle": "crop=iw*0.8:ih*0.45:iw*0.1:ih*0.2,scale=1100:-2"}
    for band, crop in bands.items():
        d = os.path.join(tmp, band)
        os.makedirs(d, exist_ok=True)
        media.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-vf",
                   f"fps=1,{crop},format=gray", "-q:v", "3", os.path.join(d, "f%05d.jpg")])
        frames = sorted(os.listdir(d))
        listing = os.path.join(tmp, "list.txt")
        for b0 in range(0, len(frames), 300):
            chunk = frames[b0:b0 + 300]
            with open(listing, "w") as f:
                f.write("\n".join(os.path.join(d, x) for x in chunk) + "\n")
            out = subprocess.run(["tesseract", listing, "stdout", "--psm", "11", "-l", "eng"],
                                 capture_output=True, text=True).stdout.split("\f")
            for i, page in enumerate(out[:len(chunk)]):
                words = [w for w in page.split() if sum(c.isalpha() for c in w) >= 3]
                if words:
                    print(f"{label} {band} {b0 + i:5d}s | {' '.join(words)[:120]}")
    # pink text (chapter cards, chapter and mission titles)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", "fps=1,scale=160:90",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    fr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 90, 160, 3).astype(np.int16)
    r, gch, bch = fr[..., 0], fr[..., 1], fr[..., 2]
    pink = (r > 190) & (bch > 120) & (r - gch > 70)
    mid = pink[:, 25:65, 16:144].sum(axis=(1, 2))
    corner = pink[:, 80:90, 110:160].sum(axis=(1, 2))
    for t in range(len(fr)):
        if mid[t] >= 25 or corner[t] >= 6:
            print(f"{label} pink {t:5d}s | middle {mid[t]} corner {corner[t]}")


def main():
    g = Google()
    st = state_mod.load(config.STATE_FILE)
    if MODE == "clean":
        return clean(g, st)
    if MODE == "scan":
        os.makedirs(WORK, exist_ok=True)
        for fid, r in st["raw"].items():
            if r.get("key") == "P2" and r.get("keep"):
                tag = "f1" if fid.startswith("1rf8") else "f2"
                path = g.download(fid, os.path.join(WORK, tag + ".webm"))
                scan_file(path, tag)
                os.remove(path)
        return
    shutil.rmtree(WORK, ignore_errors=True)
    for d in ("p1", "p2"):
        os.makedirs(os.path.join(WORK, d))

    # Part 2's two raw files, in recording order.
    p2_raw = sorted([(r["seq"], fid, r) for fid, r in st["raw"].items()
                     if r.get("key") == "P2" and r.get("keep") and not r.get("deleted")])
    if len(p2_raw) != 2:
        sys.exit(f"Expected Part 2's two kept raw files, found {len(p2_raw)}")
    (_, a_id, a_raw), (_, b_id, b_raw) = p2_raw
    a = g.download(a_id, os.path.join(WORK, "a" + os.path.splitext(a_raw["name"])[1]))
    b = g.download(b_id, os.path.join(WORK, "b" + os.path.splitext(b_raw["name"])[1]))
    print(f"Part 2 files: {a_raw['name']} {media.duration(a):.0f} s, "
          f"{b_raw['name']} {media.duration(b):.0f} s")

    # Where Chapter 1 starts.
    starts_a = markers.mission_starts(a)
    starts_b = [] if MODE == "marks" else markers.mission_starts(b)
    print("Missions starting in file 1:", starts_a)
    print("Missions starting in file 2:", starts_b)
    first = next((x for x in starts_a if x["name"] == "Gone Fishing"), None)
    cut = first["cut"] if first else None
    if not cut or abs(cut - CHAPTER1_FALLBACK) > 1:
        print(f"  using the cut seen by eye ({CHAPTER1_FALLBACK} s) instead of {cut}")
        cut = CHAPTER1_FALLBACK
    if MODE == "marks":
        return
    ends_a = markers.mission_ends(a, cut)
    ends_b = markers.mission_ends(b)
    print(f"Mission-end screens: first file {ends_a}, second file {ends_b}")

    # The intro recordings kept aside in the Inbox.
    cutoff = run.dt.datetime.fromisoformat(config.RECUT_BEFORE)
    loose, ready = g.loose_files()
    intro = [f for f in loose if f["recorded"] < cutoff]
    print(f"Intro recordings in the Inbox: {[f['name'] for f in intro]} (all arrived: {ready})")

    # Chapter 1: first file from the cut, then the second file.
    ch1_parts = [exact_trim(a, cut, None, os.path.join(WORK, "ch1-a.mp4")),
                 normalise(b, os.path.join(WORK, "ch1-b.mp4"))]
    ch1 = media.join_parts(ch1_parts, os.path.join(WORK, "chapter1-joined.mp4"))
    ch1 = drop_menus(ch1, os.path.join(WORK, "chapter1.mp4"))
    print(f"Chapter 1 video: {media.duration(ch1) / 60:.1f} min")

    checks = []
    checks.append(sheet(a, [cut + d for d in range(-12, 13, 2)] + [cut - 0.4, cut, cut + 0.4],
                        os.path.join(WORK, "cut-chapter1.jpg"), "file1 "))
    checks.append(sheet(ch1, [0, 0.5, 1, 2, 4, 8, 10, 20, 40],
                        os.path.join(WORK, "chapter1-start.jpg"), "ch1 "))
    d = media.duration(ch1)
    checks.append(sheet(ch1, [d - x for x in (60, 40, 30, 20, 12, 8, 4, 1)],
                        os.path.join(WORK, "chapter1-end.jpg"), "ch1 "))

    prologue = None
    skip = 0.0
    if intro and ready:
        pieces = []
        for i, f in enumerate(intro):
            ext = os.path.splitext(f["name"])[1].lower()
            raw = g.download(f["id"], os.path.join(WORK, f"intro{i}{ext}"))
            pieces.append(normalise(raw, os.path.join(WORK, f"intro{i}.mp4")))
            os.remove(raw)
        intro_v = media.join_parts(pieces, os.path.join(WORK, "intro.mp4"))
        tail = overlap.save_tail(intro_v, os.path.join(WORK, "intro-tail.wav"))
        found = overlap.find_overlap(tail, a)
        skip = found or 0.0
        print(f"Intro: {media.duration(intro_v) / 60:.1f} min; the first {skip:.0f} s of Part 2's "
              f"first file repeat it" if found else
              f"Intro: {media.duration(intro_v) / 60:.1f} min; no clear repeat found, nothing cut")
        lucia = exact_trim(a, skip, cut, os.path.join(WORK, "lucia.mp4"))
        seam_at = media.duration(intro_v)
        joined = media.join_parts([intro_v, lucia], os.path.join(WORK, "prologue-joined.mp4"))
        prologue = drop_menus(joined, os.path.join(WORK, "prologue.mp4"))
        pd = media.duration(prologue)
        print(f"Prologue video: {pd / 60:.1f} min")
        checks.append(sheet(prologue, [seam_at + x for x in (-20, -10, -5, -2, -1, 0, 1, 2, 5, 10)],
                            os.path.join(WORK, "prologue-seam.jpg"), "pro "))
        checks.append(sheet(prologue, [pd - x for x in (30, 20, 10, 6, 4, 2, 1, 0.3)],
                            os.path.join(WORK, "prologue-end.jpg"), "pro "))
    else:
        print("The intro recordings are not in the Inbox yet: only Chapter 1 can be checked.")

    if MODE == "check":
        parent = g.checks_folder(st)
        found = g._list(f"'{parent}' in parents and name='Re-cut check (temporary)' and trashed=false")
        folder = found[0]["id"] if found else g.drive.files().create(
            body={"name": "Re-cut check (temporary)", "parents": [parent],
                  "mimeType": "application/vnd.google-apps.folder"}, fields="id").execute()["id"]
        from googleapiclient.http import MediaFileUpload
        for f in [c for c in checks if c]:
            fid = g.drive.files().create(body={"name": os.path.basename(f), "parents": [folder]},
                                         media_body=MediaFileUpload(f, mimetype="image/jpeg"),
                                         fields="id").execute()["id"]
            print(f"SHEET {os.path.basename(f)} {fid}")
        print("CHECK FOLDER:", folder)
        state_mod.save(config.STATE_FILE, st)
        return

    if MODE != "publish":
        sys.exit("mode must be check or publish")
    if not prologue:
        sys.exit("Can't publish: the intro recordings are not in the Inbox yet.")
    publish_both(g, st, intro, prologue, ch1, a_id, b_id)


def remove_from_playlists(g, st, video_id):
    for pid in [p for p in st["playlists"].values() if p]:
        items = g.yt.playlistItems().list(part="id", playlistId=pid, videoId=video_id,
                                          maxResults=50).execute().get("items", [])
        for it in items:
            g.yt.playlistItems().delete(id=it["id"]).execute()
            print(f"  took {video_id} out of playlist {pid}")


def publish_both(g, st, intro, prologue, ch1, a_id, b_id):
    old = {k: st["missions"].pop(k) for k in ("P1", "P2") if k in st["missions"]}
    retired = {v["video_id"] for v in old.values()} | {s for v in old.values() for s in v["shorts"]}
    for e in st.get("queue") or []:
        if e["id"] in retired:
            e["state"], e["reason"] = "replaced", "re-cut Dec 14 (Prologue / Chapter 1)"
    st.setdefault("retired", {}).update({f"old-{k}": v for k, v in old.items()})
    for vid in retired:
        remove_from_playlists(g, st, vid)
    st["next_part"] = 1
    st["tail_key"] = None
    run.note(st, "Re-cut: old Part 1 and Part 2 (and their Shorts) are retired, kept private.")
    state_mod.save(config.STATE_FILE, st)

    def after_prologue(s):
        vid = s["missions"]["P1"]["video_id"]
        for f in intro:
            cleanup.register_raw(s, f, vid, "P1")
        s["used_files"] = (s.get("used_files") or []) + [f["id"] for f in intro]

    run.publish(g, st, prologue, os.path.join(WORK, "p1"), "P1", None, None, "Prologue",
                after_full_upload=after_prologue)
    for f in intro:
        g.move_to_processed(f["id"])

    tail_wav = overlap.save_tail(ch1, os.path.join(WORK, "ch1-tail.wav"))

    def after_chapter1(s):
        vid = s["missions"]["P2"]["video_id"]
        for fid in (a_id, b_id):
            r = s["raw"][fid]
            r.pop("keep", None)
            r["video"], r["key"] = vid, "P2"
        run.keep_tail(s, "P2", tail_wav)
        s["mission_count"] = 1

    run.publish(g, st, ch1, os.path.join(WORK, "p2"), "P2", 1, 1, "Gone Fishing",
                after_full_upload=after_chapter1)
    run.note(st, "Re-cut done: Part 1 = Prologue, Part 2 = Chapter 1 'Gone Fishing' (both private).")
    state_mod.save(config.STATE_FILE, st)


if __name__ == "__main__":
    main()
