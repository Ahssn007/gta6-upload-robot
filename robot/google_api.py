"""Google Drive and YouTube calls."""
import datetime as dt
import io
import os

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaInMemoryUpload, MediaIoBaseDownload

from . import config, texts
from .names import NAME_RE, VIDEO_EXT, recorded_at


def _safe(titles, descriptions):
    """YouTube refuses titles/descriptions with < or > and descriptions over 5,000 bytes."""
    def clean(t):
        return (t or "").replace("<", "\u2039").replace(">", "\u203a")
    out_t, out_d = {}, {}
    for lang in titles:
        out_t[lang] = clean(titles[lang])[:100]
    for lang in descriptions:
        d = clean(descriptions[lang])
        while len(d.encode("utf-8")) > 4900:
            d = d[: d.rfind("\n")] if "\n" in d else d[:-50]
        out_d[lang] = d
    return out_t, out_d

FOLDER_MIME = "application/vnd.google-apps.folder"


def credentials(refresh_token=None):
    missing = [k for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")
               if not getattr(config, k)]
    if missing:
        raise SystemExit("Missing secrets: " + ", ".join(missing))
    return Credentials(None, refresh_token=refresh_token or config.GOOGLE_REFRESH_TOKEN,
                       token_uri="https://oauth2.googleapis.com/token",
                       client_id=config.GOOGLE_CLIENT_ID,
                       client_secret=config.GOOGLE_CLIENT_SECRET, scopes=config.SCOPES)


class Google:
    def __init__(self):
        creds = credentials()
        drive_creds = credentials(config.DRIVE_REFRESH_TOKEN) if config.DRIVE_REFRESH_TOKEN else creds
        self.drive = build("drive", "v3", credentials=drive_creds, cache_discovery=False)
        self.yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        self.analytics = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
        self.check_channel()

    def check_channel(self):
        mine = self.yt.channels().list(part="id", mine=True).execute().get("items", [])
        ids = [c["id"] for c in mine]
        if config.YOUTUBE_CHANNEL_ID not in ids:
            raise SystemExit(f"Signed in to channel {ids}, expected {config.YOUTUBE_CHANNEL_ID}. "
                             "Nothing uploaded.")

    # ---------- Drive ----------
    def _list(self, q, fields="files(id,name,mimeType,modifiedTime,createdTime,size)"):
        items, token = [], None
        while True:
            resp = self.drive.files().list(q=q, fields="nextPageToken," + fields, pageSize=200,
                                           pageToken=token, orderBy="name").execute()
            items += resp.get("files", [])
            token = resp.get("nextPageToken")
            if not token:
                return items

    def mission_folders(self):
        """Ready mission folders in the Inbox, sorted by chapter then mission."""
        folders = self._list(f"'{config.DRIVE_INBOX_ID}' in parents and trashed=false "
                             f"and mimeType='{FOLDER_MIME}'")
        now = dt.datetime.now(dt.timezone.utc)
        ready, problems = [], {}
        for f in folders:
            match = NAME_RE.match(f["name"])
            if not match:
                problems[f["name"]] = "name doesn't start with C<chapter> M<mission>"
                continue
            files = [x for x in self._list(f"'{f['id']}' in parents and trashed=false")
                     if x["name"].lower().endswith(VIDEO_EXT)]
            if not files:
                continue
            newest = max(dt.datetime.fromisoformat(x["modifiedTime"].replace("Z", "+00:00"))
                         for x in files)
            if now - newest < dt.timedelta(minutes=config.FOLDER_QUIET_MINUTES):
                continue  # still uploading
            ready.append({
                "id": f["id"], "folder_name": f["name"],
                "chapter": int(match.group(1)), "mission": int(match.group(2)),
                "name": match.group(3).strip(),
                # PS5 file names carry the recording time, so name order is time order.
                "files": sorted(files, key=lambda x: (x["name"], x.get("createdTime", ""))),
            })
        ready.sort(key=lambda r: (r["chapter"], r["mission"]))
        return ready, problems

    def loose_files(self, folder_id=None):
        """Video files lying loose in the Inbox (or another folder), oldest recording first.

        Returns (files, ready). ready is False while a file is still arriving."""
        folder_id = folder_id or config.DRIVE_INBOX_ID
        files = [x for x in self._list(f"'{folder_id}' in parents and trashed=false "
                                       f"and mimeType!='{FOLDER_MIME}'",
                                       fields="files(id,name,mimeType,modifiedTime,createdTime,size,"
                                              "videoMediaMetadata(durationMillis))")
                 if x["name"].lower().endswith(VIDEO_EXT)]
        for x in files:
            x["recorded"] = recorded_at(x["name"], x.get("createdTime"))
            ms = (x.get("videoMediaMetadata") or {}).get("durationMillis")
            x["duration"] = int(ms) / 1000 if ms else None
        files.sort(key=lambda x: (x["recorded"], x["name"]))
        if not files:
            return [], True
        now = dt.datetime.now(dt.timezone.utc)
        newest = max(dt.datetime.fromisoformat(
            (x.get("createdTime") or x["modifiedTime"]).replace("Z", "+00:00")) for x in files)
        ready = now - newest >= dt.timedelta(minutes=config.LOOSE_QUIET_MINUTES)
        return files, ready

    def download(self, file_id, path):
        request = self.drive.files().get_media(fileId=file_id)
        with io.FileIO(path, "wb") as fh:
            downloader = MediaIoBaseDownload(fh, request, chunksize=64 * 1024 * 1024)
            done = False
            while not done:
                status, done = downloader.next_chunk(num_retries=5)
                if status:
                    print(f"  download {int(status.progress() * 100)}%")
        return path

    def move_to_processed(self, folder_id, from_id=None):
        """Works for a mission folder or a single loose file."""
        self.drive.files().update(fileId=folder_id, addParents=config.DRIVE_PROCESSED_ID,
                                  removeParents=from_id or config.DRIVE_INBOX_ID, fields="id").execute()

    def side_folder(self, st):
        """The "Side activities" folder next to the Inbox: recordings dropped there become
        Shorts only (never Walkthrough parts). Made by the robot if it isn't there."""
        fid = st.get("side_folder_id")
        if fid:
            try:
                meta = self.drive.files().get(fileId=fid, fields="id,trashed").execute()
                if not meta.get("trashed"):
                    return fid
            except Exception:
                pass
        parents = self.drive.files().get(fileId=config.DRIVE_INBOX_ID,
                                         fields="parents").execute().get("parents") or []
        found = self._list(f"'{parents[0]}' in parents and trashed=false and "
                           f"mimeType='{FOLDER_MIME}' and name='{config.DRIVE_SIDE_NAME}'") if parents else []
        if found:
            st["side_folder_id"] = found[0]["id"]
        else:
            body = {"name": config.DRIVE_SIDE_NAME, "mimeType": FOLDER_MIME, "parents": parents[:1]}
            st["side_folder_id"] = self.drive.files().create(body=body, fields="id").execute()["id"]
            print(f"  made the '{config.DRIVE_SIDE_NAME}' folder next to the Inbox")
        return st["side_folder_id"]

    def delete_file(self, file_id):
        """Delete a raw recording from Drive for good (skips the Trash, which still uses space).
        Returns True if it is gone (also when it was already gone)."""
        from googleapiclient.errors import HttpError
        try:
            self.drive.files().delete(fileId=file_id).execute()
            return True
        except HttpError as exc:
            if exc.resp.status == 404:
                return True
            print(f"  could not delete {file_id}: {exc}")
            return False

    def storage(self):
        """Drive space in GB: {"limit", "used", "free"} (None if Drive doesn't say)."""
        q = self.drive.about().get(fields="storageQuota").execute().get("storageQuota", {})
        gb = 1024 ** 3
        limit, used = q.get("limit"), q.get("usage")
        if not limit or used is None:
            return None
        return {"limit": round(int(limit) / gb, 1), "used": round(int(used) / gb, 1),
                "free": round((int(limit) - int(used)) / gb, 1)}

    def write_status(self, text, file_id=None):
        """Write 'Robot status.txt' next to the Inbox (in "GTA 6 Recordings"), never inside it.

        Updates the same file each day; makes it again if it was deleted. Returns its id."""
        media = MediaInMemoryUpload(text.encode("utf-8"), mimetype="text/plain")
        if file_id:
            try:
                self.drive.files().update(fileId=file_id, media_body=media, fields="id").execute()
                return file_id
            except Exception:
                pass  # deleted or moved: make a new one
        parents = self.drive.files().get(fileId=config.DRIVE_INBOX_ID,
                                         fields="parents").execute().get("parents") or []
        body = {"name": config.DRIVE_STATUS_NAME, "mimeType": "text/plain", "parents": parents[:1]}
        return self.drive.files().create(body=body, media_body=media, fields="id").execute()["id"]

    def checks_folder(self, st):
        """'Robot checks' folder next to the Inbox, for probe pictures and notes."""
        fid = st.get("checks_folder_id")
        if fid:
            return fid
        parents = self.drive.files().get(fileId=config.DRIVE_INBOX_ID,
                                         fields="parents").execute().get("parents") or []
        body = {"name": "Robot checks", "mimeType": FOLDER_MIME, "parents": parents[:1]}
        st["checks_folder_id"] = self.drive.files().create(body=body, fields="id").execute()["id"]
        return st["checks_folder_id"]

    def put_check_file(self, st, path, mimetype):
        body = {"name": os.path.basename(path), "parents": [self.checks_folder(st)]}
        return self.drive.files().create(body=body, media_body=MediaFileUpload(path, mimetype=mimetype),
                                         fields="id").execute()["id"]

    # ---------- YouTube ----------
    def upload_video(self, path, titles, descriptions, is_short=False):
        """Always uploads PRIVATE with no publish time. Publishing is a separate step
        (release) that only happens after the video passed its checks."""
        titles, descriptions = _safe(titles, descriptions)
        body = {
            "snippet": {
                "title": titles["en"], "description": descriptions["en"],
                "tags": texts.TAGS + (["shorts"] if is_short else []),
                "categoryId": "20",  # Gaming
                "defaultLanguage": "en", "defaultAudioLanguage": "en",
            },
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                       "embeddable": True},
            "localizations": {lang: {"title": titles[lang], "description": descriptions[lang]}
                              for lang in texts.LANGS if lang != "en"},
        }
        media = MediaFileUpload(path, chunksize=64 * 1024 * 1024, resumable=True,
                                mimetype="video/mp4")
        request = self.yt.videos().insert(part="snippet,status,localizations", body=body,
                                          media_body=media)
        response = None
        while response is None:
            status, response = request.next_chunk(num_retries=5)
            if status:
                print(f"  upload {int(status.progress() * 100)}%")
        print("  uploaded", response["id"])
        return response["id"]

    def check_videos(self, video_ids):
        """What the API shows about each private upload: processing, rejection, blocks.

        Returns {id: (state, reason)} with state "ok", "wait" or "problem". The API does not
        show ordinary Content ID claims (those are only in YouTube Studio), so a claim that
        doesn't block the video is caught by the review in Studio, not here."""
        out = {}
        for i in range(0, len(video_ids), 50):
            chunk = video_ids[i:i + 50]
            resp = self.yt.videos().list(part="status,contentDetails", id=",".join(chunk)).execute()
            found = {v["id"]: v for v in resp.get("items", [])}
            for vid in chunk:
                v = found.get(vid)
                if not v:
                    out[vid] = ("problem", "video not found (removed?)")
                    continue
                st, cd = v.get("status", {}), v.get("contentDetails", {})
                up = st.get("uploadStatus")
                if up == "rejected":
                    out[vid] = ("problem", f"rejected by YouTube: {st.get('rejectionReason')}")
                elif up == "failed":
                    out[vid] = ("problem", f"upload failed: {st.get('failureReason')}")
                elif up in ("uploaded",):
                    out[vid] = ("wait", "still processing")
                elif (cd.get("regionRestriction") or {}).get("blocked"):
                    blocked = cd["regionRestriction"]["blocked"]
                    out[vid] = ("problem", f"blocked in {len(blocked)} countries (likely a copyright claim)")
                elif (cd.get("regionRestriction") or {}).get("allowed") is not None:
                    out[vid] = ("problem", "only allowed in some countries (likely a copyright claim)")
                else:
                    out[vid] = ("ok", "")
        return out

    def release(self, video_id, publish_at):
        """Give a checked private video its publish time (YouTube makes it public then)."""
        when = publish_at.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        self.yt.videos().update(part="status", body={"id": video_id, "status": {
            "privacyStatus": "private", "publishAt": when, "selfDeclaredMadeForKids": False,
            "embeddable": True, "license": "youtube", "publicStatsViewable": True}}).execute()

    def set_thumbnail(self, video_id, jpg):
        try:
            self.yt.thumbnails().set(videoId=video_id,
                                     media_body=MediaFileUpload(jpg, mimetype="image/jpeg")).execute()
        except Exception as exc:  # needs a phone-verified channel
            print("  thumbnail not set:", exc)

    def add_captions(self, video_id, srt_path, lang="en", name="English"):
        self.yt.captions().insert(
            part="snippet",
            body={"snippet": {"videoId": video_id, "language": lang, "name": name,
                              "isDraft": False}},
            media_body=MediaFileUpload(srt_path, mimetype="application/octet-stream"),
        ).execute()

    def update_texts(self, video_id, titles, descriptions, is_short=False):
        """Rewrite a video's title, description, tags and translations (keeps its privacy)."""
        titles, descriptions = _safe(titles, descriptions)
        cur = self.yt.videos().list(part="snippet", id=video_id).execute().get("items", [])
        if not cur:
            raise RuntimeError(f"video {video_id} not found")
        snip = cur[0]["snippet"]
        body = {"id": video_id,
                "snippet": {"title": titles["en"], "description": descriptions["en"],
                            "tags": texts.TAGS + (["shorts"] if is_short else []),
                            "categoryId": snip.get("categoryId", "20"),
                            "defaultLanguage": "en",
                            "defaultAudioLanguage": snip.get("defaultAudioLanguage", "en")},
                "localizations": {lang: {"title": titles[lang], "description": descriptions[lang]}
                                  for lang in texts.LANGS if lang != "en"}}
        self.yt.videos().update(part="snippet,localizations", body=body).execute()

    def caption_langs(self, video_id):
        resp = self.yt.captions().list(part="snippet", videoId=video_id).execute()
        return {c["snippet"]["language"]: c["id"] for c in resp.get("items", [])}

    def download_caption(self, caption_id, out_path):
        data = self.yt.captions().download(id=caption_id, tfmt="srt").execute()
        with open(out_path, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return out_path

    def update_playlist(self, playlist_id, kind, chapter=None):
        titles = {lang: texts.playlist_title(kind, lang, chapter) for lang in texts.LANGS}
        body = {"id": playlist_id,
                "snippet": {"title": titles["en"], "defaultLanguage": "en",
                            "description": texts.CHANNEL_DESCRIPTION["en"].split("\n")[0]},
                "localizations": {lang: {"title": titles[lang],
                                         "description": texts.CHANNEL_DESCRIPTION[lang].split("\n")[0]}
                                  for lang in texts.LANGS if lang != "en"}}
        self.yt.playlists().update(part="snippet,localizations", body=body).execute()

    def playlist(self, state, key, kind, chapter=None):
        if key in state["playlists"]:
            return state["playlists"][key]
        titles = {lang: texts.playlist_title(kind, lang, chapter) for lang in texts.LANGS}
        body = {
            "snippet": {"title": titles["en"], "defaultLanguage": "en",
                        "description": texts.CHANNEL_DESCRIPTION["en"].split("\n")[0]},
            "status": {"privacyStatus": "public"},
            "localizations": {lang: {"title": titles[lang],
                                     "description": texts.CHANNEL_DESCRIPTION[lang].split("\n")[0]}
                              for lang in texts.LANGS if lang != "en"},
        }
        resp = self.yt.playlists().insert(part="snippet,status,localizations", body=body).execute()
        state["playlists"][key] = resp["id"]
        return resp["id"]

    def add_to_playlist(self, playlist_id, video_id):
        self.yt.playlistItems().insert(part="snippet", body={"snippet": {
            "playlistId": playlist_id,
            "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()

    def channel_text(self):
        """What the channel shows now: English description and the translations."""
        ch = self.yt.channels().list(part="brandingSettings,localizations", mine=True).execute()["items"][0]
        return ((ch.get("brandingSettings") or {}).get("channel") or {}).get("description", ""), \
            {k: v.get("description", "") for k, v in sorted((ch.get("localizations") or {}).items())}

    def set_banner(self, png_path):
        """Upload the channel banner (2560x1440, under 6 MB) and put it on the channel."""
        url = self.yt.channelBanners().insert(
            media_body=MediaFileUpload(png_path, mimetype="image/png")).execute()["url"]
        me = self.yt.channels().list(part="brandingSettings", mine=True).execute()["items"][0]
        branding = me.get("brandingSettings", {})
        branding.setdefault("image", {})["bannerExternalUrl"] = url
        self.yt.channels().update(part="brandingSettings",
                                  body={"id": me["id"], "brandingSettings": branding}).execute()
        check = self.yt.channels().list(part="brandingSettings", mine=True).execute()["items"][0]
        return url, (check.get("brandingSettings", {}).get("image") or {}).get("bannerExternalUrl")

    def setup_channel(self):
        """One time: channel description and keywords in all three languages."""
        me = self.yt.channels().list(part="brandingSettings,localizations", mine=True).execute()
        channel = me["items"][0]
        branding = channel.get("brandingSettings", {})
        branding.setdefault("channel", {})
        branding["channel"].update({"description": texts.CHANNEL_DESCRIPTION["en"],
                                    "keywords": texts.CHANNEL_KEYWORDS,
                                    "defaultLanguage": "en"})
        # The channel may already use regional keys set in Studio (ar_EG, ur_PK, en_US):
        # write our text under those keys too, so no old translation is left showing.
        keys = set(channel.get("localizations") or {}) | {l for l in texts.LANGS if l != "en"}
        localizations = {}
        for key in keys:
            lang = key.split("_")[0].split("-")[0]
            if lang in texts.LANGS:
                localizations[key] = {"title": "GTA 6 Gameplay by Ahsan",
                                      "description": texts.CHANNEL_DESCRIPTION[lang]}
        # YouTube refuses brandingSettings together with any other part, so two updates:
        # first the English text and default language, then the translations.
        self.yt.channels().update(part="brandingSettings", body={
            "id": channel["id"], "brandingSettings": branding}).execute()
        self.yt.channels().update(part="localizations", body={
            "id": channel["id"], "localizations": localizations}).execute()
        return channel["id"]

    def weekly_numbers(self, days=7):
        """Numbers only. Impressions and click-through rate are not in the Analytics API;
        they are read in YouTube Studio."""
        end = dt.date.today()
        start = end - dt.timedelta(days=days)
        q = dict(ids="channel==MINE", startDate=start.isoformat(), endDate=end.isoformat())
        report = self.analytics.reports().query(
            **q, metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
                         "subscribersGained,subscribersLost",
            dimensions="video", sort="-views", maxResults=25).execute()
        totals = self.analytics.reports().query(
            ids="channel==MINE", startDate=(end - dt.timedelta(days=365)).isoformat(),
            endDate=end.isoformat(),
            metrics="estimatedMinutesWatched,subscribersGained,subscribersLost").execute()
        extra = {}
        for name, dim, n in (("Traffic sources", "insightTrafficSourceType", 10),
                             ("Countries", "country", 10)):
            try:
                extra[name] = self.analytics.reports().query(
                    **q, metrics="views,estimatedMinutesWatched", dimensions=dim,
                    sort="-views", maxResults=n).execute()
            except Exception as exc:
                print(f"  {name} not read:", exc)
        return report, totals, extra
