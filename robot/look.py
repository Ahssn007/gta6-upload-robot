"""The hourly look (light, about a minute): delete raw files that are safe to delete, and
say whether the Inbox has new, fully uploaded recordings worth a processing run.
Never gives anything a publish time: that happens only in the daily run."""
import json
import os

from . import cleanup, config, state as state_mod, status


def look():
    from .google_api import Google
    g = Google()
    st = state_mod.load(config.STATE_FILE)
    deleted = cleanup.cleanup_raw(g, st)
    files, ready = g.loose_files()
    used, clips = set(st.get("used_files") or []), st.get("clips") or {}
    new = sorted(f["id"] for f in files if f["id"] not in used and f["id"] not in clips)
    work = bool(new) and ready and new != sorted(st.get("inbox_waiting") or [])
    # Side activities: anything new and fully uploaded there is work too.
    side = st.get("side_folder_id")
    if side and not work:
        try:
            sfiles, sready = g.loose_files(side)
            snew = [f for f in sfiles if f["id"] not in (st.get("side_done") or {})]
            if snew and sready:
                print(f"{len(snew)} side-activity recording(s) ready: starting a processing run.")
                work = True
        except Exception as exc:
            print("  could not look in Side activities:", exc)
    if new and not ready:
        print(f"{len(new)} new file(s) in the Inbox, still arriving; looking again next hour.")
    elif work:
        print(f"{len(new)} new file(s) ready in the Inbox: starting a processing run.")
    else:
        print("Nothing new to process.")
    try:
        drive = g.storage()
    except Exception as exc:
        drive = None
        print("  Drive space not read:", exc)
    if drive:
        print(f"Google Drive: {drive['free']} GB free of {drive['limit']} GB")
    # Refresh the status file with the new Drive space (the stock itself changes only in runs).
    try:
        with open(config.STOCK_FILE, encoding="utf-8") as fh:
            stock = json.load(fh)
        stock.update(cleanup.counts(st), drive=drive)
        with open(config.STOCK_FILE, "w", encoding="utf-8") as fh:
            json.dump(stock, fh, indent=2)
            fh.write("\n")
        if deleted or drive:
            st["status_file_id"] = g.write_status(status.stock_text(stock), st.get("status_file_id"))
    except (OSError, ValueError, KeyError) as exc:
        print("  status not refreshed:", exc)
    state_mod.save(config.STATE_FILE, st)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(f"work={'true' if work else 'false'}\n")
    return work


if __name__ == "__main__":
    look()
