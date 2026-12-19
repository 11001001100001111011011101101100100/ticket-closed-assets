"""
Ticket Closed: add the day's 6 AM Daily News video to that month's tiktok.csv, so Muse can post it to TikTok.
Version 1.1 (12/19/2026; 1.0 12/18/2026). Python 3.8+ stdlib only. Run by .github/workflows/tiktok-news-row.yml after the 6 AM job pushes.

  python tools/tiktok_news_row.py <repo root> [YYYY-MM-DD ...]

With no dates it checks today and yesterday (America/New_York). For each date that has
<year>/<MM-Month>/daily-news/<date>_news.txt it adds one row (Slot "Daily News") to <year>/<MM-Month>/tiktok.csv,
unless a Daily News row for that date is already there. Never changes or removes other rows. Never posts anything.
Caption = the txt's IG CAPTION block with #TechTok added. tiktok.csv stays UTF-8 with BOM, CRLF row endings.
Prints one line per date: added / exists / no news. Exit 0 always unless the repo root is wrong.
1.1 (engagement item 4): when the news txt has a "PINNED COMMENT:" block and the month tiktok.csv already has a
"Pinned comment" column (files written by tiktok_mark 1.2 from February 2027 on), the text goes in that column. This
script never adds the column to an existing file, so the December and January files Muse reads keep their exact
header; for those months the text stays in the news txt. Text only: nothing comments or pins.
"""
import csv, datetime as dt, os, re, sys

COLS = ["Date", "Day", "Time (ET)", "Slot", "File", "TikTok caption", "TikTok status", "Notes"]
POST_TIME = "6:30 AM"            # Muse posts the news to TikTok at 6:30 AM ET (David, Dec 18 2026)
RAW = "https://raw.githubusercontent.com/11001001100001111011011101101100100/ticket-closed-assets/main/"
TT_MAX = 2200


def et_today():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("America/New_York")).date()
    except Exception:  # no tz data: UTC-5 is close enough to pick the day
        return (dt.datetime.utcnow() - dt.timedelta(hours=5)).date()


def month_dir(root, d):
    return os.path.join(root, f"{d:%Y}", f"{d:%m}-{d:%B}")


def ig_caption(txt):
    m = re.search(r"^IG CAPTION:\s*$", txt, re.M)
    if not m:
        return ""
    rest = txt[m.end():]
    s = re.search(r"^(POST STATUS:|TikTok:|Facebook:|Instagram:|PINNED COMMENT:)", rest, re.M)
    return (rest[:s.start()] if s else rest).strip()


def pinned(txt):
    """1.1: the PINNED COMMENT block text (before the caption blocks), or ''."""
    m = re.search(r"^PINNED COMMENT:\s*\n(.*?)(?:\n\s*\n|\Z)", txt, re.M | re.S)
    return m.group(1).strip() if m else ""


def tiktok_caption(ig):
    lines = ig.rstrip().split("\n")
    if lines and lines[-1].lstrip().startswith("#"):
        if "#TechTok" not in lines[-1]:
            lines[-1] = "#TechTok " + lines[-1].lstrip()
    else:
        lines.append("#TechTok")
    return "\n".join(lines)


def time_key(t):
    try:
        return dt.datetime.strptime(t.strip(), "%I:%M %p").time()
    except ValueError:
        return dt.time(23, 59)


def add_row(root, d):
    mdir = month_dir(root, d)
    base = os.path.join(mdir, "daily-news", f"{d:%Y-%m-%d}_news")
    if not os.path.isfile(base + ".txt"):
        return "no news"
    path = os.path.join(mdir, "tiktok.csv")
    rows, cols = [], COLS
    if os.path.isfile(path):
        with open(path, encoding="utf-8-sig", newline="") as f:
            rd = csv.DictReader(f)
            cols, rows = rd.fieldnames or COLS, list(rd)
    ds = f"{d:%Y-%m-%d}"
    if any(r.get("Date") == ds and r.get("Slot") == "Daily News" for r in rows):
        return "exists"
    with open(base + ".txt", encoding="utf-8") as f:
        raw = f.read()
    cap = tiktok_caption(ig_caption(raw))
    pin = pinned(raw)   # written only if the file already has the column (extrasaction="ignore" drops it otherwise)
    rel = os.path.relpath(base + ".mp4", root).replace(os.sep, "/")
    notes = f"repo video {RAW}{rel}; added by tiktok_news_row.py"
    if not os.path.isfile(base + ".mp4"):
        status, notes = "No video today (card only), not for TikTok", "6 AM job built no mp4"
    elif not cap:
        status, notes = "Caption missing, check the news txt", notes
    elif len(cap) > TT_MAX:
        status, notes = "Caption over 2,200 characters, shorten before posting", notes
    else:
        status = "To post on TikTok"
    rows.append({"Date": ds, "Day": f"{d:%a}", "Time (ET)": POST_TIME, "Slot": "Daily News", "File": rel,
                 "TikTok caption": cap, "TikTok status": status, "Notes": notes, "Pinned comment": pin})
    rows.sort(key=lambda r: (r.get("Date", ""), time_key(r.get("Time (ET)", ""))))
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\r\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)
    return "added: " + status


def main(argv):
    if len(argv) < 2 or not os.path.isdir(os.path.join(argv[1], "tools")):
        print(__doc__)
        return 2
    root = argv[1]
    if len(argv) > 2:
        dates = [dt.date.fromisoformat(a) for a in argv[2:]]
    else:
        t = et_today()
        dates = [t - dt.timedelta(days=1), t]
    for d in dates:
        print(f"{d:%Y-%m-%d}: {add_row(root, d)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
