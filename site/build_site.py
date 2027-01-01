"""
ScriptName: build_site.py | Author: David | CreatedDate: 12/30/2026 | LastModified: 12/31/2026 | Version: 1.16
Description: Build the Ticket Closed website (or its preview) from a checkout of ticket-closed-assets.
             --live shows only posts the CSVs mark as posted and embeds episodes from YouTube.
             Episode pictures are cut from the repo video when it is there, else YouTube's thumbnail is used.
             Copies site/static/ (share image, favicons) and attaches each post's public link when a CSV has one.
             --live also writes a page per episode, Quick Scan, Full Scan, Daily News card, Noon Ticket, Fix of the Day
             and Reel (episode_pages.py), the Meet the cast page, the 404 page, the sitemap and the Fix of the Day
             RSS feed.
             Read-only on the repo. Writes only inside --out. Posts nothing, pushes nothing.
Tags: ticket-closed, static-site, github-pages | Requires: Python 3.9+, Pillow, ffmpeg | RemoteExecution: No | GUIIntegration: No

[SYNAPSE]
{"ScriptName":"build_site.py",
 "Category":"Web",
 "Inputs":["repo","out","live","months","episode-months","as-of","posted-only","umami-id"],
 "Outputs":["index.html","data.js","img/","video/","episode/","quick-scan/","full-scan/","news/","noon/","fix/","reel/","cast/","404.html","sitemap.xml","feed.xml","JSON summary"],
 "Async":false,
 "Parallel":true,
 "PSVersion":"n/a (Python)",
 "GUIReady":false}
[/SYNAPSE]
"""
import argparse
import csv
import json
import logging
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from PIL import Image

import episode_pages

log = logging.getLogger("build_site")

UMAMI_SRC = "https://analytics.standbyprime.com/script.js"

# Episodes that are on the YouTube channel but were posted before youtube.csv recorded them.
# Kept here so the posting jobs' CSV stays untouched. Checked on the channel 12/30/2026.
EARLIER_EPISODES = {"2026-12-26": "6cnLpwUllR4", "2026-12-27": "1KbAcTp1ol0"}

# Posted by hand before the posting jobs kept a record; the CSV row says "Scheduled/posted (per David)".
EARLIER_REELS = {"2026-12-03"}
# Reels before this date have no "<NAME> vs. DAVID" line or pinned comment, and Dec 1-7 have no cover picture.
FIRST_VS_REEL = "2026-12-19"

# Unnumbered fixes (Dec 4-10) whose caption has no title line; the card file holds the title in capitals only.
EARLIER_FIX_TITLES = {
    "2026-12-04": "Worried about disk errors?", "2026-12-05": "Outlook stuck on loading profile?",
    "2026-12-06": "Windows Search finds nothing?", "2026-12-07": "No sound and the volume is fine?",
    "2026-12-08": "Group Policy not applying?", "2026-12-09": "Want a quick Defender scan?",
    "2026-12-10": "Support wants the serial number?",
}

# Post time (ET) per series. A post is visible only when date + time <= --as-of.
POST_TIMES = {"news": "06:00", "chad": "09:58", "noon": "12:00", "fix": "14:00", "reel": "20:00"}


def read_text(path):
    return episode_pages.SITE_LINE.sub("", path.read_text(encoding="utf-8-sig").replace("\r\n", "\n"))


def block(text, start, end):
    """Text between two markers, or '' when the start marker is missing."""
    found = re.search(re.escape(start) + r"(.*?)(?=" + end + r"|\Z)", text, re.S)
    return found.group(1).strip("\n") if found else ""


def is_due(date, kind, as_of, posted=None):
    if posted is not None and (date, kind) not in posted:
        return False
    return as_of is None or datetime.fromisoformat(f"{date}T{POST_TIMES[kind]}") <= as_of


SLOT_KINDS = {"Daily News": "news", "Photo meme": "noon", "Fix of the Day": "fix", "Reel": "reel", "Episode": "chad"}


def posted_keys(repo, months):
    """(date, kind) pairs the posting jobs marked as posted on Facebook or Instagram, or on YouTube."""
    keys = set()
    for month in months:
        for name, columns in (("schedule.csv", ("Facebook status", "Instagram status")),
                              ("youtube.csv", ("YouTube status",))):
            listing = repo / month / name
            if not listing.exists():
                continue
            with listing.open(encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    if any((row.get(c) or "").upper().startswith("POSTED") for c in columns):
                        keys.add((row["Date"], SLOT_KINDS.get(row["Slot"])))
    return keys


# A post's public address, taken only from a cell that holds one. Never built from an ID.
POST_URL = re.compile(r"https://(?:youtu\.be/|(?:www\.)?(?:youtube|facebook|instagram|tiktok)\.com/)[\w./?=&@%-]+")
LINK_SOURCES = (("youtube.csv", ("URL", "YouTube status")), ("schedule.csv", ("Facebook URL", "Facebook status")),
                ("schedule.csv", ("Instagram URL", "Instagram status")),
                ("youtube.csv", ("Facebook URL",)), ("youtube.csv", ("Instagram URL",)),   # episodes with no schedule row
                ("tiktok.csv", ("TikTok URL", "TikTok status")))


def post_links(repo, months):
    """(date, kind) -> public link. YouTube wins, then Facebook, Instagram, TikTok."""
    links = {}
    for name, columns in LINK_SOURCES:
        for month in months:
            listing = repo / month / name
            if not listing.exists():
                continue
            with listing.open(encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    found = next((m for m in (POST_URL.search(row.get(c) or "") for c in columns) if m), None)
                    if found:
                        links.setdefault((row["Date"], SLOT_KINDS.get(row["Slot"])), found.group(0).rstrip("."))
    return links


def parse_fix(path):
    """A Fix of the Day card file. Numbered ('Fix #N: Title') from Dec 19; older ones have no number."""
    text = read_text(path)
    caption = block(text, "FACEBOOK CAPTION:\n", r"\nINSTAGRAM CAPTION:")
    lines = caption.split("\n")
    numbered = re.match(r"Fix #(\d+):\s*(.+)", lines[0])
    header = re.search(r"^TITLE:\s*(.+)$", text, re.M)
    if numbered:
        num, title = int(numbered.group(1)), numbered.group(2).strip()
    elif header and lines[0].strip().upper() == header.group(1).strip().upper():
        num, title = None, lines[0].strip()
    else:
        num, title = None, EARLIER_FIX_TITLES.get(path.name[:10])
    run = re.search(r"\n\n([^\n]+?) and run:\n(.*?)\n\nHeads up:", caption, re.S)
    tail = re.search(r"Heads up:\s*(.*?)\s*Why it works:\s*(.*?)\s*Ticket closed\.\s*\(Resolution:\s*(.*?)\.?\)", caption, re.S)
    if not (title and run and tail):
        raise ValueError("fix text is missing a title, command or heads-up")
    intro = [p.strip() for p in caption[:run.start()].split("\n\n")]
    summary = " ".join(p for p in intro if p and p != title and not p.startswith("Fix #"))
    tags = [t for t in re.findall(r"#(\w+)", caption.rstrip().split("\n")[-1])
            if t not in ("ITHumor", "HelpDesk", "FixOfTheDay", "TicketClosed")]
    return {
        "num": num, "title": title,
        "summary": summary or title, "runin": run.group(1), "code": run.group(2),
        "warn": tail.group(1), "why": tail.group(2), "res": tail.group(3), "tags": tags,
    }


# The noon caption asks for comments, which the website does not have. The page links to the story form instead.
COMMENT_INVITE = re.compile(r"\s*Drop your [^.?!\n]*?in the comments[.!]?\s*(?:\U0001F447)?", re.I)


# Noon Tickets of Dec 4-28 were "what the user says / what David hears" comics. Their text files hold only the caption,
# so the words drawn on each poster are kept here (taken from tools/manga_data.py and tools/noon_data.py).
EARLY_NOON = json.loads((Path(__file__).resolve().parent / "early-noon.json").read_text(encoding="utf-8"))


def parse_noon(path):
    text = read_text(path)
    joke = block(text, "JOKE:\n", r"\nCAPTION:").strip()
    early = EARLY_NOON.get(path.name[:10])
    if early and not joke:
        caption = block(text, "CAPTION (Facebook and Instagram):\n", r"\n\Z")
        lines = [line.strip() for line in re.sub(r"\s*\U0001F447[^\n]*", "", caption).split("\n")]
        return {"title": early["title"], "pairs": [[early["who"], early["says"]], ["David", early["hears"]]],
                "caption": " ".join(line for line in lines if line and not line.startswith("#")),
                "who": early["who"], "res": early["res"], "tall": True}
    if not joke:
        raise ValueError("noon text has no JOKE block")
    pairs = [line.split(": ", 1) if ": " in line else ["", line] for line in joke.split("\n")]
    # the recorded caption minus the lines already drawn on the poster, the submit line and the hashtags
    drawn = {line.strip() for line in joke.split("\n")}
    rest = [line.strip() for line in block(text, "CAPTION:\n", r"\n\Z").split("\n")
            if line.strip() and line.strip() not in drawn
            and not line.startswith("Got a worse one? Submit your ticket")   # the site has its own Submit link
            and not re.fullmatch(r"(#\w+\s*)+", line.strip())]
    return {"title": pairs[0][1].strip("“”\""), "pairs": pairs,
            "caption": COMMENT_INVITE.sub("", " ".join(rest)).strip()}


def parse_reel(path):
    text = read_text(path)
    title = re.search(r"^TITLE:\s*(.+)$", text, re.M)
    who = re.search(r"customer (\w+)", text)
    if title and path.name[:10] < FIRST_VS_REEL:
        # The caption is a hook line, then a question. Dec 1-3 are text cards with no customer.
        caption = [p.strip() for p in block(text, "CAPTION (Facebook and Instagram):\n", r"\n\Z").split("\n\n")]
        if not caption[0]:
            raise ValueError("reel text has no caption")
        ask = re.sub(r"\s*\U0001F447.*", "", caption[1], flags=re.S) if len(caption) > 1 else ""
        return {"title": title.group(1).strip(), "who": who.group(1).capitalize() if who else "",
                "line": caption[0], "ask": ask}
    line = re.search(r"^([A-Z]+) vs\. DAVID:\s*(.+)$", text, re.M)
    if not (title and line):
        raise ValueError("reel text has no TITLE or vs. line")
    return {"title": title.group(1).strip(), "who": (who.group(1) if who else line.group(1)).capitalize(),
            "line": line.group(2).strip(), "ask": block(text, "PINNED COMMENT:\n", r"\n\n")}


# Daily News captions before Dec 19 open with this label, so their first sentence is not a title.
NEWS_LABEL = "Satire from Ticket Closed: Daily News."
# Where the Facebook caption ends in a news text file.
AFTER_CAPTION = (r"\n(?:IG CAPTION|INSTAGRAM CAPTION|PINNED COMMENT|POST STATUS|STORY NOTE|CARD|IMAGE|RAW URL):"
                 r"|\n(?:Facebook|Instagram|TikTok):")
WORD = r"[A-Za-z0-9]+(?:[-.][A-Za-z0-9]+)*"


def sentence_case(headline, reference):
    """An all-capitals card headline as a sentence. Names keep the casing the post's own text gives them."""
    names, plain = {}, set()
    for found in re.finditer(WORD, reference):
        word, before = found.group(0), reference[:found.start()].rstrip(" \"'(\u201c")
        if word.islower():
            plain.add(word)
        elif any(c.isupper() for c in word[1:]):
            names.setdefault(word.lower(), word)
        elif word[0].isupper() and before and before[-1] not in ".!?:\n":
            names.setdefault(word.lower(), word)
    def cased(found):
        word = found.group(0)
        kept = names.get(word)
        if word != "it" and kept and (word not in plain or any(c.isupper() for c in kept[1:])):
            return kept
        return word
    text = re.sub(WORD, cased, headline.lower())
    return re.sub(r"(^[\"'\u201c]?|[.!?] [\"'\u201c]?)([a-z])", lambda m: m.group(1) + m.group(2).upper(), text)


def parse_news(path):
    text = read_text(path)
    caption = (block(text, "FB CAPTION:\n", AFTER_CAPTION) or block(text, "FACEBOOK CAPTION:\n", AFTER_CAPTION))
    clean = re.sub(r"[ \t]*#\w+", "", caption).replace("Follow for daily IT memes!", "")
    body = [p.strip() for p in clean.split("\n") if p.strip()]
    if not body:
        raise ValueError("news text has no caption")
    found = re.search(r"^HEADLINE:\s*(.+)$", text, re.M)
    headline = found.group(1).strip() if found else ""
    facts = re.search(r"^FACTS USED:\s*(.+)$", text, re.M)
    named = sentence_case(headline, f"{clean}\n{facts.group(1) if facts else ''}") if headline else ""
    who = re.search(r"customer:\s*(\w+)", text) or re.search(r"\b([A-Z]+) vs\. DAVID", caption)
    lead = body[0].removeprefix(NEWS_LABEL).strip()
    first = re.split(r"(?<=[.!?:])\s", lead)[0].rstrip(":")
    title = named if named and body[0].startswith(NEWS_LABEL) else first
    return {"title": title, "text": lead,
            # page-only fields, kept out of data.js
            "headline": named or title, "body": body, "who": who.group(1).lower() if who else ""}


def save_image(source, dest, width):
    if not dest.exists():
        with Image.open(source) as image:
            image = image.convert("RGB")
            height = round(image.height * width / image.width)
            image.resize((width, height), Image.LANCZOS).save(dest, "WEBP", quality=80, method=6)


def run_ffmpeg(args):
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", *args], check=True, timeout=300)


def save_video(source, dest, crf):
    if dest.exists():
        return
    if crf is None:  # live site: the repo video is already small enough to copy
        shutil.copyfile(source, dest)
    else:
        run_ffmpeg(["-i", str(source), "-vf", "scale=540:-2", "-c:v", "libx264", "-crf", str(crf),
                    "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k",
                    "-movflags", "+faststart", str(dest)])


def save_frame(source, dest, width):
    """A Reel's picture when it has no cover file: the frame at 6 seconds, when both panels are showing."""
    if not dest.exists():
        frame = dest.with_suffix(".png")
        run_ffmpeg(["-ss", "6", "-i", str(source), "-frames:v", "1", str(frame)])
        save_image(frame, dest, width)
        frame.unlink()


def episode_poster(source, video_id, out, date):
    """A sharp picture for an episode: the opening frame of the repo video. YouTube's small thumbnail if there is none."""
    name, frame = f"img/{date}-chad.webp", out / "img" / f"{date}-chad.png"
    if source.is_file():
        try:
            if not (out / name).exists():
                run_ffmpeg(["-i", str(source), "-frames:v", "1", str(frame)])
                with Image.open(frame) as image:
                    width = min(image.width, 720)
                save_image(frame, out / name, width)
                frame.unlink()
            return name
        except (OSError, subprocess.SubprocessError) as error:
            log.warning("episode picture %s: %s; using the YouTube thumbnail", date, error)
    return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"


def build(repo, out, months, episode_months, as_of, posted_only=False, live=False, umami_id=""):
    (out / "img").mkdir(parents=True, exist_ok=True)
    (out / "video").mkdir(parents=True, exist_ok=True)
    posts, skipped, media_jobs, pages, fix_pages, noon_pages = [], [], [], [], [], []
    news_pages, reel_pages = [], []
    posted = posted_keys(repo, [*months, *episode_months]) if posted_only else None
    if posted is not None:
        posted |= {(date, "chad") for date in EARLIER_EPISODES} | {(date, "reel") for date in EARLIER_REELS}

    links = post_links(repo, sorted({*months, *episode_months}))
    links.update({(date, "chad"): f"https://www.youtube.com/shorts/{video}"   # YouTube still wins over TikTok
                  for date, video in EARLIER_EPISODES.items() if "youtu" not in links.get((date, "chad"), "")})

    def add(kind, date, parsed, images=(), video=None):
        entry = {"kind": kind, "date": date, **parsed, "images": [], "video": None, "url": links.get((date, kind))}
        for index, source in enumerate(images):
            name = f"img/{date}-{kind}{'' if len(images) == 1 else f'-{index + 1}'}.webp"
            media_jobs.append((save_frame if source.suffix == ".mp4" else save_image, source, out / name, 720))
            entry["images"].append(name)
        if video:
            name = f"video/{date}-{kind}.mp4"
            media_jobs.append((save_video, video, out / name, None if live else 30))
            entry["video"] = name
        posts.append(entry)

    for month in months:
        base = repo / month
        specs = [("fix", "daily-fix", "_fix", parse_fix), ("noon", "daily-meme", "_meme", parse_noon),
                 ("reel", "daily-reel", "_reel", parse_reel)]
        for kind, folder, suffix, parser in specs:
            for txt in sorted((base / folder).glob(f"*{suffix}.txt")):
                date = txt.name[:10]
                if not is_due(date, kind, as_of, posted):
                    continue
                try:
                    art = base / folder / f"{date}{'_reel_cover' if kind == 'reel' else suffix}.jpg"
                    video = base / folder / f"{date}_reel.mp4" if kind == "reel" else None
                    if video and not art.exists():
                        art = video
                    parsed = parser(txt)
                    add(kind, date, parsed, [art], video)
                    if live and kind == "fix":
                        fix_pages.append({"kind": "fix", "date": date, "source": art, **parsed})
                        posts[-1]["page"] = episode_pages.path_of(fix_pages[-1])
                    elif live and kind == "noon":
                        noon_pages.append({"kind": "noon", "date": date, "source": art, **parsed})
                        posts[-1]["page"] = episode_pages.path_of(noon_pages[-1])
                    elif live and kind == "reel":
                        cover = out / posts[-1]["images"][0] if art == video else art
                        reel_pages.append({"kind": "reel", "date": date, "source": cover, **parsed})
                        posts[-1]["page"] = episode_pages.path_of(reel_pages[-1])
                except (ValueError, OSError) as error:
                    skipped.append(f"{txt.name}: {error}")
        news_dates = set()
        # carousel files sort first, so a carousel day is not also listed as a single card
        for txt in sorted((base / "daily-news").glob("*.txt"), key=lambda f: ("carousel" not in f.name, f.name)):
            date = txt.name[:10]
            if date in news_dates or not is_due(date, "news", as_of, posted):
                continue
            try:
                slides = sorted((base / "daily-news").glob(f"{date}_news-[0-9].jpg"))
                images = slides or [base / "daily-news" / f"{date}_news.jpg"]
                if not images[0].exists():
                    images = [base / "daily-news" / f"{date}_news.png"]
                parsed = parse_news(txt)
                extra = {key: parsed.pop(key) for key in ("headline", "body", "who")}
                add("news", date, parsed, images)
                if live:
                    news_pages.append({"kind": "news", "date": date, "sources": images, **parsed, **extra})
                    posts[-1]["page"] = episode_pages.path_of(news_pages[-1])
                news_dates.add(date)
            except (ValueError, OSError) as error:
                skipped.append(f"{txt.name}: {error}")

    for month in episode_months:
        listing = repo / month / "youtube.csv"
        if not listing.exists():
            continue
        with listing.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                date, source = row["Date"], repo / row["File"]
                video_id = (row.get("Video ID") or "").strip() or EARLIER_EPISODES.get(date, "")
                if not re.fullmatch(r"[\w-]{11}", video_id):
                    video_id = ""
                playable = bool(video_id) if live else source.exists()
                if row["Slot"] != "Episode" or not playable or not is_due(date, "chad", as_of, posted):
                    continue
                name = re.match(r"CHAD vs\. DAVID Episode (\d+):\s*(.+?)\s*(#Shorts)?$", row["YouTube title"])
                if not name:
                    skipped.append(f"{date}: episode title not in the series format")
                    continue
                description = episode_pages.SITE_LINE.sub("", row["YouTube description"])
                story = re.split(r"\s*(?:What|How|New |#)", description)[0].strip()
                entry = {"num": int(name.group(1)), "title": name.group(2), "text": story}
                if live:
                    if any(e["num"] == entry["num"] for e in pages):  # a page address is never reused
                        skipped.append(f"{date}: episode {entry['num']} already has a page")
                        continue
                    picture = episode_poster(source, video_id, out, date)
                    pages.append({"kind": "chad", "date": date, "num": entry["num"], "title": entry["title"],
                                  "description": description, "youtube": video_id, "picture": picture})
                    add("chad", date, {**entry, "youtube": video_id, "page": episode_pages.path_of(pages[-1])})
                    posts[-1]["images"] = [picture]
                    continue
                poster = out / "img" / f"{date}-chad.webp"
                if not poster.exists():
                    run_ffmpeg(["-ss", "2", "-i", str(source), "-frames:v", "1", "-vf", "scale=540:-2", str(poster)])
                add("chad", date, entry, (), source)
                posts[-1]["images"] = [f"img/{date}-chad.webp"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        for future in [pool.submit(*job) for job in media_jobs]:
            future.result()

    shutil.copytree(Path(__file__).resolve().parent / "static", out, dirs_exist_ok=True)
    logo = out / "img" / "logo.webp"
    save_image(repo / "tools" / "ticket_closed_logo.png", logo, 160)
    posts.sort(key=lambda p: (p["date"], POST_TIMES[p["kind"]]))
    every = sorted({*months, *episode_months})
    recap_pages = episode_pages.recaps(repo, every) if live else []
    links_by_site = (episode_pages.all_links(repo, every, LINK_SOURCES, POST_URL, SLOT_KINDS)
                     if live else {})
    weekly = [{"kind": r["kind"], "date": r["date"], "time": r["time"], "title": r["title"], "youtube": r["youtube"],
               "url": links_by_site.get((r["date"], r["kind"]), {}).get("YouTube") or episode_pages.watch_url(r),
               "page": episode_pages.path_of(r), "images": [f"https://i.ytimg.com/vi/{r['youtube']}/hqdefault.jpg"]}
              for r in recap_pages]  # kept out of TC_POSTS so they never count as episodes
    def js(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    flag = "window.TC_LIVE=true;" if live else ""
    (out / "data.js").write_text(f"{flag}window.TC_POSTS={js(posts)};window.TC_RECAPS={js(weekly)};\n", encoding="utf-8")
    page = (Path(__file__).resolve().parent / "index.html").read_text(encoding="utf-8")
    if live:
        page = re.sub(r'<div class="wrap"><p class="note">.*?</p></div>\n', "", page)
        page = page.replace("<title>Ticket Closed site preview</title>", "<title>Ticket Closed: IT Memes</title>")
        if re.fullmatch(r"[0-9a-f-]{36}", umami_id):  # visit counting, live site only
            tag = f'<script defer src="{UMAMI_SRC}" data-website-id="{umami_id}"></script>\n</head>'
            page = page.replace("</head>", tag, 1)
    (out / "index.html").write_text(page, encoding="utf-8")
    if live:
        umami = (f'<script defer src="{UMAMI_SRC}" data-website-id="{umami_id}"></script>'
                 if re.fullmatch(r"[0-9a-f-]{36}", umami_id) else "")
        episode_pages.write_pages(repo, out, pages + recap_pages, links_by_site, umami,
                                  fixes=sorted(fix_pages, key=lambda f: f["date"]),
                                  noons=sorted(noon_pages, key=lambda n: n["date"]),
                                  news=sorted(news_pages, key=lambda n: n["date"]),
                                  reels=sorted(reel_pages, key=lambda r: r["date"]),
                                  latest=posts[::-1][:8])
    counts = {kind: sum(p["kind"] == kind for p in posts) for kind in POST_TIMES}
    return {"counts": counts, "skipped": skipped}


def main():
    cli = argparse.ArgumentParser(description="Build the Ticket Closed preview site data.")
    cli.add_argument("--repo", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--live", action="store_true",
                     help="Website mode: all months from Dec 2026, posted posts only, YouTube episodes.")
    cli.add_argument("--umami-id", default="", help="Umami website ID; adds the visit counter to the live site.")
    cli.add_argument("--months", nargs="+")
    cli.add_argument("--episode-months", nargs="*")
    cli.add_argument("--as-of", type=datetime.fromisoformat, default=None,
                     help="ET time like 2027-01-02T13:00. Hides posts due later. Omit to include all.")
    cli.add_argument("--posted-only", action="store_true",
                     help="Show only posts the CSVs mark as posted.")
    options = cli.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stderr)
    try:
        folders = sorted(f"{p.parent.name}/{p.name}" for p in options.repo.glob("20[0-9][0-9]/[0-1][0-9]-*"))
        months = options.months or ([m for m in folders if m >= "2026/12"] if options.live else ["2027/01-January"])
        episode_months = options.episode_months
        if episode_months is None:
            episode_months = folders if options.live else ["2026/12-December"]
        result = build(options.repo, options.out, months, episode_months, options.as_of,
                       options.posted_only or options.live, options.live, options.umami_id)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
        log.error("build failed: %s", error)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
