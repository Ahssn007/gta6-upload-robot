"""One-off research (run by hand in Actions): what the most-viewed GTA 6 videos' titles and
thumbnails look like, plus candidate frames from our own footage for new thumbnail samples.
Writes everything to research/ (uploaded as a workflow artifact, never committed)."""
import io, json, os, subprocess, sys, urllib.request
sys.path.insert(0, os.getcwd())
from PIL import Image, ImageDraw, ImageStat
from googleapiclient.discovery import build
from robot.google_api import Google, credentials

OUT = "research"
os.makedirs(f"{OUT}/thumbs", exist_ok=True)
yt = build("youtube", "v3", credentials=credentials(), cache_discovery=False)
QUERIES = [("en", "GTA 6 walkthrough", "long"), ("en", "GTA 6 mission walkthrough", "any"),
           ("en", "GTA 6 gameplay part 1", "any"), ("en", "GTA 6 full game", "long"),
           ("ar", "تختيم قراند 6", "any"), ("ar", "قراند 6 مترجم", "any"),
           ("ar", "GTA 6 تختيم مترجم", "any"), ("en", "GTA 6 shorts", "short"),
           ("ar", "قراند 6 shorts", "short")]
found = {}
for lang, q, dur in QUERIES:
    kw = dict(part="snippet", q=q, type="video", order="viewCount", maxResults=25,
              publishedAfter="2026-11-01T00:00:00Z", relevanceLanguage=lang)
    if dur != "any":
        kw["videoDuration"] = dur
    for it in yt.search().list(**kw).execute().get("items", []):
        found.setdefault(it["id"]["videoId"], {"queries": []})["queries"].append(q)
ids = list(found)
for i in range(0, len(ids), 50):
    for v in yt.videos().list(part="snippet,statistics,contentDetails",
                              id=",".join(ids[i:i + 50])).execute().get("items", []):
        sn, stt = v["snippet"], v.get("statistics", {})
        th = sn["thumbnails"]
        found[v["id"]].update({
            "title": sn["title"], "channel": sn["channelTitle"], "published": sn["publishedAt"][:10],
            "views": int(stt.get("viewCount", 0)), "likes": int(stt.get("likeCount", 0) or 0),
            "duration": v["contentDetails"]["duration"], "lang": sn.get("defaultAudioLanguage"),
            "thumb": (th.get("maxres") or th.get("high") or th.get("medium"))["url"]})
rows = sorted((dict(id=k, **v) for k, v in found.items() if "views" in v),
              key=lambda r: -r["views"])


def analyse(path):
    im = Image.open(path).convert("RGB").resize((640, 360))
    hsv = im.convert("HSV")
    h, s, v = [ImageStat.Stat(c).mean[0] for c in hsv.split()]
    small = im.resize((8, 8))
    colours = sorted(small.getcolors(64) or [], reverse=True)[:3]
    ocr = ""
    try:
        ocr = subprocess.run(["tesseract", path, "-", "-l", "eng+ara", "--psm", "11"],
                             capture_output=True, text=True, timeout=60).stdout
    except Exception:
        pass
    words = " ".join(w for w in ocr.split() if len(w) > 1)[:120]
    return {"saturation": round(s), "brightness": round(v),
            "colours": ["#%02x%02x%02x" % c[1] for c in colours], "ocr": words}


for n, r in enumerate(rows[:60], 1):
    path = f"{OUT}/thumbs/{n:02}.jpg"
    try:
        urllib.request.urlretrieve(r["thumb"], path)
        r.update(analyse(path))
        r["n"] = n
    except Exception as exc:
        print("thumb failed", r["id"], exc)
json.dump(rows, open(f"{OUT}/videos.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("=== TOP VIDEOS ===")
for r in rows[:60]:
    print(json.dumps({k: r.get(k) for k in ("n", "views", "duration", "published", "channel", "title",
                                            "saturation", "brightness", "colours", "ocr")},
                     ensure_ascii=False))

print("=== BY QUERY ===")
for lang, q, dur in QUERIES:
    print("##", q)
    for r in [r for r in rows if q in r["queries"]][:12]:
        print(json.dumps({k: r.get(k) for k in ("n", "views", "duration", "channel", "title", "ocr")},
                         ensure_ascii=False))

# Views as a multiple of each channel's own median (last 30 uploads), long videos only.
import re, statistics
def secs(d):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    dd, h, mi, se = [int(x or 0) for x in m.groups()] if m else (0, 0, 0, 0)
    return dd * 86400 + h * 3600 + mi * 60 + se
longs = [r for r in rows if secs(r.get("duration")) >= 600 and secs(r.get("duration")) < 5 * 3600]
chans = {}
for r in longs[:40]:
    chans.setdefault(r["channel"], []).append(r)
print("=== OUTLIERS (long videos, views / channel median of last 30 uploads) ===")
cache = {}
for r in longs[:40]:
    try:
        cid = yt.videos().list(part="snippet", id=r["id"]).execute()["items"][0]["snippet"]["channelId"]
        if cid not in cache:
            up = yt.channels().list(part="contentDetails", id=cid).execute()["items"][0][
                "contentDetails"]["relatedPlaylists"]["uploads"]
            vids = [i["contentDetails"]["videoId"] for i in yt.playlistItems().list(
                part="contentDetails", playlistId=up, maxResults=30).execute().get("items", [])]
            vs = [int(v["statistics"].get("viewCount", 0)) for v in yt.videos().list(
                part="statistics", id=",".join(vids)).execute().get("items", [])]
            cache[cid] = statistics.median(vs) if len(vs) >= 4 else None
        med = cache[cid]
        if med:
            print(json.dumps({"n": r.get("n"), "multiple": round(r["views"] / med, 2), "views": r["views"],
                              "median": int(med), "channel": r["channel"], "title": r["title"]},
                             ensure_ascii=False))
    except Exception as exc:
        print("median failed", r["channel"], exc)

# Contact sheets of the thumbnails, 4 x 4, numbered.
thumbs = sorted(f for f in os.listdir(f"{OUT}/thumbs"))
for s in range(0, len(thumbs), 16):
    sheet = Image.new("RGB", (4 * 480, 4 * 270), "black")
    d = ImageDraw.Draw(sheet)
    for j, f in enumerate(thumbs[s:s + 16]):
        im = Image.open(f"{OUT}/thumbs/{f}").convert("RGB").resize((480, 270))
        x, y = (j % 4) * 480, (j // 4) * 270
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + 46, y + 30], fill="black")
        d.text((x + 6, y + 6), f[:2], fill="yellow")
    sheet.save(f"{OUT}/sheet-{s // 16 + 1}.jpg", quality=85)

# Candidate frames from our own Part 2 footage (still in Drive).
st = json.load(open("state/state.json"))
g = Google()
os.makedirs(f"{OUT}/frames", exist_ok=True)
for fid, info in (st.get("raw") or {}).items():
    if info.get("key") != "P2" or info.get("deleted"):
        continue
    src = f"/tmp/{fid}.webm"
    try:
        g.download(fid, src)
    except Exception as exc:
        print("download failed", fid, exc)
        continue
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", src], capture_output=True, text=True).stdout or 0)
    step = max(dur / 40, 5)
    t = 5.0
    while t < dur - 2:
        out = f"{OUT}/frames/{fid[:6]}-{int(t):05}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.1f}", "-i", src, "-frames:v", "1",
                        "-vf", "scale=1280:-2", "-q:v", "3", "-y", out])
        t += step
    os.remove(src)
frames = sorted(os.listdir(f"{OUT}/frames"))
print("frames:", len(frames))
for s0 in range(0, len(frames), 20):
    sheet = Image.new("RGB", (5 * 384, 4 * 216), "black")
    d = ImageDraw.Draw(sheet)
    for j, f in enumerate(frames[s0:s0 + 20]):
        im = Image.open(f"{OUT}/frames/{f}").convert("RGB").resize((384, 216))
        x, y = (j % 5) * 384, (j // 5) * 216
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + 150, y + 22], fill="black")
        d.text((x + 4, y + 5), f[:-4], fill="yellow")
    sheet.save(f"{OUT}/frames-sheet-{s0 // 20 + 1}.jpg", quality=85)

# Hand the files over through Drive: one temporary folder beside the robot's checks.
parent = g.checks_folder(st)
folder = g.drive.files().create(body={"name": "Thumbnail research (temporary)", "parents": [parent],
                                      "mimeType": "application/vnd.google-apps.folder"},
                                fields="id").execute()["id"]
from googleapiclient.http import MediaFileUpload
up = [f for f in os.listdir(OUT) if f.endswith(".jpg")] + [f"frames/{f}" for f in frames]
for f in up + ["videos.json"]:
    g.drive.files().create(body={"name": f.replace("/", "_"), "parents": [folder]},
                           media_body=MediaFileUpload(f"{OUT}/{f}"), fields="id").execute()
print("DRIVE FOLDER:", folder, "files:", len(up) + 1)
