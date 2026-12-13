"""One-off probe (run by hand): where does GTA 6 show a mission's name when it starts?
OCRs the lower part of the screen once a second in Part 2's first raw file and hands
frame sheets over through a temporary Drive folder."""
import glob, os, subprocess, sys
sys.path.insert(0, os.getcwd())
from PIL import Image, ImageDraw
from robot.google_api import Google
from robot import state as state_mod, config

g = Google()
st = state_mod.load(config.STATE_FILE)
FID = "1rf8Li8dHC17e0LdmOjCFHNbnPtNzBxpT"
os.makedirs("probe/f", exist_ok=True)
src = "probe/raw.webm"
g.download(FID, src)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-vf", "fps=1,scale=1280:-2",
                "-q:v", "4", "probe/f/%05d.jpg"], check=True)
frames = sorted(glob.glob("probe/f/*.jpg"))
print("frames", len(frames))
hits = []
for i, f in enumerate(frames):
    im = Image.open(f)
    band = im.crop((0, int(im.height * 0.55), im.width, im.height)).convert("L")
    band.save("probe/band.png")
    out = subprocess.run(["tesseract", "probe/band.png", "stdout", "--psm", "11"],
                         capture_output=True, text=True).stdout
    words = [w for w in out.split() if sum(c.isalpha() for c in w) >= 3]
    if words:
        print(f"{i:05d}", " ".join(words)[:160])
        hits.append(i)
# sheets of the lower screen every second around the chapter start and the very start
pick = list(range(0, 120, 2)) + list(range(480, 760, 2))
pick = [p for p in pick if p < len(frames)]
up = []
for s in range(0, len(pick), 30):
    part = pick[s:s + 30]
    sheet = Image.new("RGB", (5 * 384, 6 * 216), (0, 0, 0))
    for k, p in enumerate(part):
        t = Image.open(frames[p]).resize((384, 216))
        ImageDraw.Draw(t).text((4, 4), str(p), fill=(255, 255, 0))
        sheet.paste(t, ((k % 5) * 384, (k // 5) * 216))
    name = f"probe/sheet-{part[0]:05d}.jpg"
    sheet.save(name, quality=80)
    up.append(name)
parent = g.checks_folder(st)
folder = g.drive.files().create(body={"name": "Title probe (temporary)", "parents": [parent],
                                      "mimeType": "application/vnd.google-apps.folder"},
                                fields="id").execute()["id"]
from googleapiclient.http import MediaFileUpload
for f in up + [frames[p] for p in range(len(frames))][:0]:
    g.drive.files().create(body={"name": os.path.basename(f), "parents": [folder]},
                           media_body=MediaFileUpload(f, mimetype="image/jpeg")).execute()
# also keep every frame so single ones can be opened
for p in range(0, len(frames)):
    if p in hits or 480 <= p < 760 or p < 120:
        g.drive.files().create(body={"name": f"f{p:05d}.jpg", "parents": [folder]},
                               media_body=MediaFileUpload(frames[p], mimetype="image/jpeg")).execute()
print("DRIVE FOLDER:", folder)
