"""The robot's memory between runs, kept in state/state.json in the repo."""
import json
import os

DEFAULT = {
    "next_part": 1,          # "Part N" counter for full missions
    "missions": {},          # "C1M1" -> {part, video_id, shorts, uploaded_at, name}
    "playlists": {},         # "full" / "shorts" / "chapter-1" -> playlist id
    "hook_index": 0,
    "opener_index": 0,
    "last_mission_key": None,
    "skipped": {},           # folder name -> reason, so a bad folder is reported once
    # Loose recordings in the Inbox:
    "cursor": None,          # {"file_id", "name", "offset"}: where the next video starts
    "mission_count": 0,      # missions found so far (by their end screen)
    "used_files": [],        # Drive ids of recordings fully posted (moved to Processed)
    "clips": {},             # Drive id of a short clip -> its Short's video id
    # Every upload, in order, waiting for its copyright check before getting a publish time.
    # {"id", "kind": "full"|"short", "slot", "parent", "key", "uploaded", "state", "reason"}
    "queue": [],
    "notes": [],             # things Claude should look at or ask Ahsan about
}


def load(path):
    if not os.path.exists(path):
        return json.loads(json.dumps(DEFAULT))
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for key, value in DEFAULT.items():
        data.setdefault(key, json.loads(json.dumps(value)))
    return data


def save(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
