"""The stock and Drive report Claude reads ('Robot status.txt' in Drive, state/stock.json)."""
import datetime as dt
from zoneinfo import ZoneInfo

from . import config

TZ = ZoneInfo(config.TIMEZONE)


def stock_text(stock):
    f, s = stock["full"], stock["short"]
    when = dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    drive = stock.get("drive")
    lines = [
        f"GTA 6 channel robot: stock on {when} Riyadh",
        "",
        f"DAYS BANKED: {stock['full_days']}  ({'LOW, under ' + str(config.LOW_STOCK_DAYS) + ' days' if stock['low'] else 'ok'}; "
        f"1 full video a day at the normal pace)",
        f"Pace now: {stock['pace']}; at this pace the stock lasts about {stock['days_left']} day(s)",
        f"Full videos not public yet: {f['total']}  (scheduled {f['scheduled']}, ready {f['ready']}, "
        f"in review {f['in_review']}; held for copyright {f['held']})",
        f"Shorts not public yet: {s['total']}  (scheduled {s['scheduled']}, ready {s['ready']}, "
        f"in review {s['in_review']}; held for copyright {s['held']})",
        f"Raw footage still in the Inbox: {stock.get('inbox_files', 0)} file(s), "
        f"about {stock.get('inbox_minutes', 0)} min, {stock.get('inbox_gb', 0)} GB",
    ]
    for item in stock.get("inbox_list") or []:
        lines.append(f"   - {item}")
    if drive:
        lines.append(f"GOOGLE DRIVE: {drive['free']} GB free of {drive['limit']} GB "
                     f"(raw files are deleted once their video is safely on YouTube)")
    if stock.get("raw_deleted_total") is not None:
        lines.append(f"Raw files deleted from Drive so far: {stock['raw_deleted_total']}; "
                     f"waiting to be deleted: {stock.get('raw_waiting', 0)}")
    lines.append(f"Publishing: {config.PUBLISH_MODE}")
    return "\n".join(lines) + "\n"
