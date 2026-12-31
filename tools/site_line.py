#!/usr/bin/env python3
"""
ScriptName: site_line.py
Author: David
CreatedDate: 12/31/2026
LastModified: 12/31/2026
Version: 1.0
Description: Adds "More at ticketcloseditmemes.com" to every Ticket Closed caption that has not been posted yet:
             Facebook and Instagram (schedule.csv and the news carousel txt), TikTok (tiktok.csv) and YouTube
             (youtube.csv). Run by .github/workflows/site-line.yml after each push, so captions built later get it
             too. Safe to run again. Posts nothing.
Tags: captions, website, facebook, instagram, tiktok, youtube, github-actions
Requires: Python 3.8+ standard library only
RemoteExecution: Yes (GitHub Actions)
GUIIntegration: No

  python tools/site_line.py <repo root> [--today YYYY-MM-DD] [--check]
  --check   list what would change and write nothing (exit 0)
Rows dated before today (ET) and rows already posted, claimed or scheduled are never touched.
"""
import argparse, csv, datetime as dt, glob, io, os, re, sys

SITE = "ticketcloseditmemes.com"
LINE = "More at " + SITE
# Exactly youtube_post 1.0.5's description footer. youtube_post skips its footer when the description already holds
# it, so neither 1.0.4 (footer without the site) nor 1.0.5 adds a second copy.
YT_LINE = (LINE + ". Follow Ticket Closed: IT Memes on Facebook, Instagram and TikTok: @ticketclosed_itmemes")

DONE = re.compile(r"^\s*(posted|posting|scheduled|published|unknown|needs_review|pending)\b", re.I)
HAS_LINE = re.compile(r"^[ \t]*More at " + re.escape(SITE) + r"(?![/\w])", re.M | re.I)
TAIL_TAGS = re.compile(r"(?:(?<=\s)#\w+\s*)+\Z")
# caption column -> (status column, length limit, line)
COLUMNS = {
    "Facebook caption": ("Facebook status", 60000, LINE),
    "Instagram caption": ("Instagram status", 2200, LINE),
    "TikTok caption": ("TikTok status", 2200, LINE),
    "YouTube description": ("YouTube status", 5000, YT_LINE),
}


def add_line(caption, line=LINE):
    """The caption with the website line above its closing hashtags. Empty or already-lined text is unchanged."""
    if not caption.strip() or HAS_LINE.search(caption):
        return caption
    nl = "\r\n" if "\r\n" in caption else "\n"
    tags = TAIL_TAGS.search(caption)
    if tags and line == LINE:
        body = caption[:tags.start()].rstrip()
        return body + nl + line + nl + nl + tags.group(0).rstrip()
    gap = nl + nl if line == YT_LINE else nl
    return caption.rstrip() + gap + line


def fit(caption, line, limit, where):
    new = add_line(caption, line)
    size = len(new.encode("utf-8")) if line == YT_LINE else len(new)
    if new != caption and size > limit:
        print(f"SKIPPED too long ({size} > {limit}): {where}")
        return caption
    return new


def read(path):
    with open(path, "rb") as handle:
        raw = handle.read()
    return raw.startswith(b"\xef\xbb\xbf"), raw.decode("utf-8-sig")


def write(path, bom, text):
    with open(path, "wb") as handle:
        handle.write((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8"))


def do_csv(path, today, check):
    bom, text = read(path)
    rows = list(csv.reader(io.StringIO(text, newline="")))
    if not rows:
        return 0
    head, changed = rows[0], 0
    if "Date" not in head:
        return 0
    for row in rows[1:]:
        # Hand-edited rows can be shorter or longer than the header, so read by position and change nothing else.
        cells = dict(zip(head, row))
        if cells.get("Date", "").strip() < today:
            continue
        for column, (status, limit, line) in COLUMNS.items():
            if column not in cells or status not in head or DONE.match(cells.get(status, "")):
                continue
            i = head.index(column)
            where = f"{path} {cells['Date']} {cells.get('Slot', '')} [{column}]"
            new = fit(row[i], line, limit, where)
            if new != row[i]:
                row[i], changed = new, changed + 1
                print(("would add: " if check else "added: ") + where)
    if changed and not check:
        end = "\r\n" if text.split("\n", 1)[0].endswith("\r") else "\n"   # keep the file's own row endings
        out = io.StringIO(newline="")
        csv.writer(out, lineterminator=end).writerows(rows)
        write(path, bom, out.getvalue())
    return changed


def news_posted(root, day):
    """True when either platform's Daily News row for that day is already posted or claimed."""
    d = dt.date.fromisoformat(day)
    path = os.path.join(root, f"{d:%Y}", f"{d:%m}-{d:%B}", "schedule.csv")
    if not os.path.isfile(path):
        return False
    for row in csv.DictReader(io.StringIO(read(path)[1], newline="")):
        if row.get("Date") == day and row.get("Slot") == "Daily News":
            return any(DONE.match(row.get(c) or "") for c in ("Facebook status", "Instagram status"))
    return False


def do_carousel(root, path, today, check):
    """The *_news-carousel.txt captions, which TicketPost reads instead of the schedule.csv row."""
    day = os.path.basename(path)[:10]
    if day < today or news_posted(root, day):
        return 0
    bom, text = read(path)
    parts = re.split(r"^((?:FB|IG|FACEBOOK|INSTAGRAM) CAPTION:[ \t]*\r?\n)", text, flags=re.M)
    changed = 0
    for i in range(2, len(parts), 2):          # parts: head, marker, block, marker, block ...
        block = parts[i].rstrip("\r\n")
        limit = 2200 if parts[i - 1].startswith("I") else 60000
        new = fit(block, LINE, limit, f"{path} {parts[i - 1].strip()}")
        if new != block:
            parts[i], changed = new + parts[i][len(block):], changed + 1
            print(("would add: " if check else "added: ") + f"{path} {parts[i - 1].strip()}")
    if changed and not check:
        write(path, bom, "".join(parts))
    return changed


def main():
    cli = argparse.ArgumentParser(description="Add the website line to unposted Ticket Closed captions.")
    cli.add_argument("root")
    cli.add_argument("--today", default="")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    if not os.path.isdir(os.path.join(args.root, "tools")):
        print(f"not the assets repo root: {args.root}", file=sys.stderr)
        return 2
    today = args.today
    if not today:
        try:
            from zoneinfo import ZoneInfo
            today = dt.datetime.now(ZoneInfo("America/New_York")).date().isoformat()
        except Exception:   # no tz data: UTC-5 is close enough to pick the day
            today = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=5)).date().isoformat()
    months = os.path.join(args.root, "20[0-9][0-9]", "*")
    total = 0
    for name in ("schedule.csv", "tiktok.csv", "youtube.csv"):
        for path in sorted(glob.glob(os.path.join(months, name))):
            total += do_csv(path, today, args.check)
    for path in sorted(glob.glob(os.path.join(months, "daily-news", "*_news-carousel.txt"))):
        total += do_carousel(args.root, path, today, args.check)
    print(f"{total} caption(s) {'would change' if args.check else 'changed'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
