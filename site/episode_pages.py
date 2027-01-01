"""
ScriptName: episode_pages.py | Author: David | CreatedDate: 12/30/2026 | LastModified: 12/31/2026 | Version: 1.10
Description: Write one plain HTML page per CHAD vs. DAVID episode (/episode/N/), Sunday Quick Scan (/quick-scan/DATE/),
             monthly Full Scan (/full-scan/YYYY-MM/),
             Daily News (/news/DATE/), Noon Ticket (/noon/DATE/), Fix of the Day (/fix/DATE/) and Reel (/reel/DATE/),
             each with its own share tags in the served HTML, a 1200x630 share image, the sitemap, the
             Meet the cast page (/cast/), the story form (/submit/) and privacy (/privacy/) pages from site/pages/,
             the 404 page and the Fix of the Day RSS feed (/feed.xml).
             December News, Reels and Noon Tickets to Dec 28 were drawn with older character art, so their share images are drawn here from
             the current character sheets. From Jan 1, 2027 the post's own card or cover is used.
             Called by build_site.py --live. Style and footer come from index.html. Writes only inside --out.
Tags: ticket-closed, static-site, open-graph | Requires: Python 3.9+, Pillow | RemoteExecution: No | GUIIntegration: No

[SYNAPSE]
{"ScriptName":"episode_pages.py",
 "Category":"Web",
 "Inputs":["repo","out","episodes","links","umami_tag","fixes","noons","news","reels","latest"],
 "Outputs":["pages.js","episode/N/index.html","quick-scan/DATE/index.html","full-scan/YYYY-MM/index.html","news/DATE/index.html","noon/DATE/index.html","fix/DATE/index.html","reel/DATE/index.html","cast/index.html","img/cast/*.webp","404.html","submit/index.html","privacy/index.html","img/share/*.jpg","sitemap.xml","feed.xml"],
 "Async":false,
 "Parallel":false,
 "PSVersion":"n/a (Python)",
 "GUIReady":false}
[/SYNAPSE]
"""
import csv
import json
import logging
import re
import sys
from datetime import date, datetime, timedelta
from email.utils import format_datetime
from html import escape
from pathlib import Path
from string import Template
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw

# Social captions end by naming this website (tools/site_line.py); the website itself leaves that line out.
SITE_LINE = re.compile(r"\n*^More at ticketcloseditmemes\.com(?![/\w])[^\n]*", re.M)

SITE = Path(__file__).resolve().parent
INFO_PAGES = (
    ("submit/", "submit.html", "Submit Your Worst IT Ticket",
     "Send us the IT ticket that still haunts you. Keep it anonymous. A human reads every one."),
    ("privacy/", "privacy.html", "Privacy", "What the Ticket Closed story form collects and what it is for."),
)
ORIGIN = "https://ticketcloseditmemes.com"
FEED_ITEMS = 30  # newest fixes kept in the RSS feed
# Meet the cast: key, name, one line, usual ticket. The lines come from tools/cast_bible.py and characters/README.md.
CAST = (
    ("The help desk", "", (
        ("david", "David", "The help desk tech. Deadpan, patient, seen every ticket twice.", ""),)),
    ("The customers", "Each one brings a different kind of ticket.", (
        ("chad", "Chad", "Wants it done now, on a Friday, without the change ticket.", "risky changes"),
        ("brenda", "Brenda", "Locked out again, sure the password is right.", "passwords and lockouts"),
        ("tyler", "Tyler", "Swears nothing was clicked; the laptop is just slow.", "slow PCs and crashes"),
        ("gloria", "Gloria", "Saved it somewhere. Probably the desktop. Possibly as final_v2.", "lost files and email"),
        ("sam", "Sam", "Reports that the internet is broken. It is usually the Wi-Fi. Sometimes the printer.",
         "Wi-Fi, VPN and printers"))),
    ("The expert", "", (
        ("pat", "Dr. Pat Reboot", "The made-up expert quoted on Daily News cards. Very confident. A little too simple.",
         ""),)),
)
CAST_POSES = {"chad": "alarm"}  # every other character uses the calm pose
FIRST_QUICK_SCAN = date(2027, 1, 3)  # Week 1 covers Episodes 1-8; later weeks count from this Sunday
# Words a Sunday row's title may carry around the story title. The site writes its own label instead.
SCAN_NOISE = (r"(?:chad\s+vs\.?\s*david|(?:the\s+)?weekly\s+(?:series|recap)|quick\s+scan|recap|week\s*#?\s*\d+"
              r"|episodes?\s*\d+(?:\s*(?:-|\u2013|\u2014|to|through)\s*\d+)?"
              r"|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4})")
SCAN_EDGE = re.compile(rf"^(?:[\s:,|\-\u2013\u2014]+|\(\s*{SCAN_NOISE}\s*\)|{SCAN_NOISE}\b)"
                       rf"|(?:[\s:,|\-\u2013\u2014]+|\(\s*{SCAN_NOISE}\s*\)|\b{SCAN_NOISE})$", re.I)
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
log = logging.getLogger("episode_pages")

# Platform name for a recorded link, in the order the page lists them.
PLATFORMS = (("YouTube", ("youtu.be", "youtube.com"), "Watch on YouTube"), ("Facebook", ("facebook.com",), "On Facebook"),
             ("Instagram", ("instagram.com",), "On Instagram"), ("TikTok", ("tiktok.com",), "On TikTok"))


def all_links(repo, months, sources, pattern, slot_kinds):
    """(date, kind) -> {platform: url}. Only addresses a CSV cell really holds."""
    found = {}
    for name, columns in sources:
        for month in months:
            listing = repo / month / name
            if not listing.exists():
                continue
            with listing.open(encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    for column in columns:
                        match = pattern.search(row.get(column) or "")
                        if not match:
                            continue
                        url = match.group(0).rstrip(".")
                        host = url.split("/")[2].removeprefix("www.")
                        kind = scan_kind(row.get("Slot")) or slot_kinds.get(row["Slot"])
                        for platform, hosts, _ in PLATFORMS:
                            if host in hosts:
                                found.setdefault((row["Date"], kind), {}).setdefault(platform, url)
    return found


def scan_kind(slot):
    """'recap' (Quick Scan) or 'full' (Full Scan) for a CSV Slot of Recap / Monthly Recap, else None."""
    slot = (slot or "").lower()
    if "recap" not in slot:
        return None
    return "full" if "monthly" in slot else "recap"


def story_title(row):
    """The story part of a Sunday row's YouTube title, or '' when the title holds no story name."""
    text = re.sub(r"(\s*#\w+)+\s*$", "", row.get("YouTube title") or "").strip()
    while True:
        trimmed = SCAN_EDGE.sub("", text)
        if trimmed == text:
            return text
        text = trimmed


def short_date(day):
    return day.strftime("%b %d, %Y").replace(" 0", " ")


def quick_scan_fields(row, day):
    """'Quick Scan, Week 1: <story title> \u2014 Jan 3, 2027', numbered by the week of its date."""
    week = (day - FIRST_QUICK_SCAN).days // 7 + 1 if day >= FIRST_QUICK_SCAN else None
    story = story_title(row)
    name = f"Quick Scan, Week {week}" if week else "Quick Scan"
    return {"week": week, "story": story,
            "title": f"{name}: {story} \u2014 {short_date(day)}" if story else f"{name} \u2014 {short_date(day)}",
            "short": f"Quick Scan Week {week}" if week else f"Quick Scan {short_date(day)}"}


def full_scan_fields(row, day):
    """'Full Scan \u2014 January 2027': the month the title names, else the month just ended (it posts on the 1st)."""
    named = re.search(rf"\b({'|'.join(MONTHS)})\s+(20\d\d)\b", row.get("YouTube title") or "", re.I)
    if named:
        first = date(int(named.group(2)), MONTHS.index(named.group(1).capitalize()) + 1, 1)
    else:
        first = (day.replace(day=1) - timedelta(days=1 if day.day <= 15 else 0)).replace(day=1)
    label = f"{MONTHS[first.month - 1]} {first.year}"
    return {"month": f"{first:%Y-%m}", "label": label, "title": f"Full Scan \u2014 {label}", "short": f"Full Scan {label}"}


def recaps(repo, months):
    """Posted Quick Scans and Full Scans that youtube.csv records with a video ID. Never counted as episodes."""
    rows = []
    for month in months:
        listing = repo / month / "youtube.csv"
        if not listing.exists():
            continue
        with listing.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                video_id = (row.get("Video ID") or "").strip()
                if not video_id:
                    found = re.search(r"(?:youtu\.be/|shorts/|watch\?v=)([\w-]{11})", row.get("URL") or "")
                    video_id = found.group(1) if found else ""
                kind = scan_kind(row.get("Slot"))
                if (kind and re.fullmatch(r"[\w-]{11}", video_id)
                        and (row.get("YouTube status") or "").upper().startswith("POSTED")
                        and re.fullmatch(r"\d{4}-\d{2}-\d{2}", row.get("Date") or "")):
                    rows.append((row["Date"], kind, video_id, row))
    items, used = [], set()
    for day, kind, video_id, row in sorted(rows, key=lambda r: r[0]):
        fields = (full_scan_fields if kind == "full" else quick_scan_fields)(row, date.fromisoformat(day))
        item = {"kind": kind, "date": day, "youtube": video_id, **fields,
                "time": (row.get("Time (ET)") or "").strip() or "6:00 PM",
                "description": SITE_LINE.sub("", row.get("YouTube description") or "")}
        if path_of(item) in used:  # a page address is never reused
            continue
        used.add(path_of(item))
        items.append(item)
    return items


def path_of(item):
    if item["kind"] in ("fix", "noon", "news", "reel"):
        return f"{item['kind']}/{item['date']}/"
    if item["kind"] == "full":
        return f"full-scan/{item['month']}/"
    return f"episode/{item['num']}/" if item["kind"] == "chad" else f"quick-scan/{item['date']}/"


def heading(item):
    if item["kind"] == "news":
        return f"Daily News: {item['headline']}"
    if item["kind"] == "reel":
        return f"{item['who']} vs. David: {item['title']}" if item["who"] else f"Reel: {item['title']}"
    if item["kind"] == "noon":
        return f"Noon Ticket: {item['title']}"
    if item["kind"] == "fix":
        return f"Fix #{item['num']}: {item['title']}" if item["num"] else f"Fix of the Day: {item['title']}"
    if item["kind"] == "chad":
        return f"CHAD vs. DAVID Episode {item['num']}: {item['title']}"
    return f"CHAD vs. DAVID {item['title']}"


def watch_url(item):
    return (f"https://www.youtube.com/shorts/{item['youtube']}" if item["kind"] == "chad"
            else f"https://youtu.be/{item['youtube']}")


def clean_caption(description):
    """The recorded caption without its trailing hashtags."""
    return re.sub(r"(\s*#\w+)+\s*$", "", description).strip()


def summary(item):
    """First line(s) of the caption, short enough for a share card."""
    text = re.split(r"\s*(?:What|How|New episode|#)", item["description"])[0].strip() or clean_caption(item["description"])
    return text if len(text) <= 200 else text[:197].rsplit(" ", 1)[0] + "..."


def share_image(repo, item, dest):
    """1200x630 card in the Direction B look: David from the current character sheet on the left, title on the right.
    Never a video frame: early episodes show an older David."""
    sys.path.insert(0, str(repo / "tools"))
    import news_direction_b as look  # noqa: E402  (lives in the repo's tools folder)

    img = look.background(1200, 630)
    width = 420
    art = look.cut("david", "calm")
    art = art.resize((round(art.width * 520 / art.height), 520), Image.LANCZOS)
    img.paste(art, ((width - art.width) // 2, 630 - art.height), art)
    x, room = width + 44, 1200 - width - 80
    look.text(img, x, 46, "TICKET CLOSED:", 56, look.WHITE, stroke=2, shadow=5)
    look.text(img, x, 108, "CHAD VS. DAVID", 92, look.GREEN, stroke=3, shadow=6)
    title, tagline = item["title"], "Watch at ticketcloseditmemes.com"
    if item["kind"] == "recap":
        badge = f"QUICK SCAN \u00b7 WEEK {item['week']}" if item["week"] else "QUICK SCAN"
        day = date.fromisoformat(item["date"])
        title = item["story"] or short_date(day)
        tagline = f"{short_date(day)} \u00b7 ticketcloseditmemes.com"
    elif item["kind"] == "full":
        badge, title = "FULL SCAN", item["label"]
    else:
        badge = f"EPISODE {item['num']}"
    badge_width = look.width(badge, 46) + 40
    ImageDraw.Draw(img).rectangle((x, 232, x + badge_width, 298), fill=look.RED)
    look.text(img, x + 20, 236, badge, 46, look.WHITE)
    size, lines = look.fit(title.upper(), room, 180, 100, 44, max_lines=3, gap=1.08)
    for index, line in enumerate(lines):
        look.text(img, x, 330 + index * int(size * 1.08), line, size, look.WHITE, stroke=3, shadow=5)
    look.brush(img, x, x + room - 60, 540, 14)
    look.text(img, x, 566, tagline, 34, look.SUB, look.SEMI, shadow=3)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(dest, "JPEG", quality=88, optimize=True)


# Same token rules and classes as highlight() in index.html (VS Code Dark+ colors come from its style block).
CODE_TOKENS = re.compile(r"""(#[^\n]*)|("(?:[^"`]|`.)*"|'[^']*')|(\$[\w:]+)|(\[[\w.]+\])|"""
                         r"""\b(if|else|foreach|return|try|catch)\b|\b([A-Z][a-z]+-[A-Za-z]+)\b|(\s-[A-Za-z]+)|\b(\d+(?:[KMG]B)?)\b""")


def highlight(code):
    out, last = [], 0
    for found in CODE_TOKENS.finditer(code):
        out.append(escape(code[last:found.start()]))
        out.append(f'<span class="{"csvtkfpn"[found.lastindex - 1]}">{escape(found.group(0))}</span>')
        last = found.end()
    return "".join(out) + escape(code[last:])


def poster_share_image(repo, source, dest, series, badge, title, tagline):
    """1200x630 card: the post's own poster on the left, its series, badge and title on the right."""
    sys.path.insert(0, str(repo / "tools"))
    import news_direction_b as look  # noqa: E402  (lives in the repo's tools folder)

    img = look.background(1200, 630)
    with Image.open(source) as art:
        width = min(round(art.width * 630 / art.height), 630)
        height = round(art.height * width / art.width)
        img.paste(art.convert("RGB").resize((width, height), Image.LANCZOS), (0, (630 - height) // 2))
    ImageDraw.Draw(img).rectangle((width, 0, width + 8, 630), fill=look.GREEN)
    x, room = width + 44, 1200 - width - 80
    look.text(img, x, 46, "TICKET CLOSED:", 56, look.WHITE, stroke=2, shadow=5)
    look.text(img, x, 112, series, 72, look.GREEN, stroke=3, shadow=6)
    badge_width = look.width(badge, 46) + 40
    ImageDraw.Draw(img).rectangle((x, 222, x + badge_width, 288), fill=look.RED)
    look.text(img, x + 20, 226, badge, 46, look.WHITE)
    size, lines = look.fit(title.upper(), room, 196, 90, 36, max_lines=4, gap=1.08)
    for index, line in enumerate(lines):
        look.text(img, x, 320 + index * int(size * 1.08), line, size, look.WHITE, stroke=3, shadow=5)
    look.brush(img, x, x + room - 60, 540, 14)
    look.text(img, x, 566, tagline, 34 if room >= 560 else 28, look.SUB, look.SEMI, shadow=3)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(dest, "JPEG", quality=88, optimize=True)


def search_title(item):
    """A Fix page title with the words people type into a search box: Windows, and PowerShell where it applies."""
    name, runin = heading(item), item["runin"].lower()
    shell = "PowerShell" if "powershell" in runin else "Command Prompt" if "command prompt" in runin else ""
    words = [w for w in ("Windows", shell) if w and w.lower() not in name.lower()]
    return f"{name} ({' '.join(words)})" if words else name


def pager_links(series, at, short_name):
    """Previous and next buttons within one series, with a Random button between them."""
    pager = []
    for step, label in ((-1, "\u2190 {}"), (1, "{} \u2192")):
        other = series[at + step] if 0 <= at + step < len(series) else None
        pager.append(f'<span><a class="btn" href="/{path_of(other)}">{escape(label.format(short_name(other)))}</a></span>'
                     if other else "<span></span>")
    # random.js picks the page; without scripts the button goes to the home page
    pager.insert(1, '<span><a class="btn" href="/" data-random>Random</a></span>')
    return "".join(pager)


def write_fix_pages(repo, out, fixes, links, style, footer, social, umami_tag):
    """One page per posted Fix of the Day, oldest first. Returns their addresses."""
    template = Template((SITE / "fix.html").read_text(encoding="utf-8"))
    urls = []
    for at, item in enumerate(fixes):
        folder = path_of(item)
        slug = folder.strip("/").replace("/", "-")
        badge = f"FIX #{item['num']}" if item["num"] else date.fromisoformat(item["date"]).strftime("%b %d, %Y").upper()
        poster_share_image(repo, item["source"], out / "img" / "share" / f"{slug}.jpg", "FIX OF THE DAY", badge,
                           item["title"], "Copy it at ticketcloseditmemes.com")
        recorded = links.get((item["date"], "fix"), {})
        buttons = "".join(f'<a class="btn" href="{escape(recorded[name])}" target="_blank" rel="noopener">{text} \u2197</a>'
                          for name, _, text in PLATFORMS if name in recorded)
        url = f"{ORIGIN}/{folder}"
        short = item["summary"] if len(item["summary"]) <= 200 else item["summary"][:197].rsplit(" ", 1)[0] + "..."
        why = item["why"][:1].upper() + item["why"][1:]
        html = template.substitute(
            title=escape(heading(item)), description=escape(short), url=url,
            page_title=escape(search_title(item)), search_description=escape(clip(f"{search_title(item)}. {short}")),
            image=f"{ORIGIN}/img/share/{slug}.jpg", style=style, footer=footer, social=social, analytics=umami_tag,
            date=date.fromisoformat(item["date"]).strftime("%a, %b %d, %Y").replace(" 0", " "),
            summary=escape(item["summary"]), runin=escape(item["runin"]), code=highlight(item["code"]),
            warn=escape(item["warn"]), why=escape(why), resolution=escape(item["res"]), links=buttons,
            card=f"/img/{item['date']}-fix.webp",
            pager=pager_links(fixes, at, lambda f: f"Fix #{f['num']}" if f["num"]
                              else date.fromisoformat(f["date"]).strftime("%b %d").replace(" 0", " ")))
        (out / folder).mkdir(parents=True, exist_ok=True)
        (out / folder / "index.html").write_text(html, encoding="utf-8")
        urls.append(url)
        log.info("fix page: /%s", folder)
    return urls


def write_noon_pages(repo, out, noons, links, style, footer, social, umami_tag):
    """One page per posted Noon Ticket, oldest first. Returns their addresses."""
    template = Template((SITE / "noon.html").read_text(encoding="utf-8"))
    urls = []
    for at, item in enumerate(noons):
        folder = path_of(item)
        slug = folder.strip("/").replace("/", "-")
        day = date.fromisoformat(item["date"])
        dest, stamp, tagline = out / "img" / "share" / f"{slug}.jpg", short_date(day).upper(), "Read more at ticketcloseditmemes.com"
        if item.get("who"):  # the comics of Dec 4-28 use older character art
            cast_share_image(repo, dest, item["who"].lower(), "NOON TICKET", stamp, item["title"], tagline)
        else:
            poster_share_image(repo, item["source"], dest, "NOON TICKET", stamp, item["title"], tagline)
        recorded = links.get((item["date"], "noon"), {})
        buttons = "".join(f'<a class="btn" href="{escape(recorded[name])}" target="_blank" rel="noopener">{text} \u2197</a>'
                          for name, _, text in PLATFORMS if name in recorded)
        lines = " / ".join(f"{who}: {line}" if who else line for who, line in item["pairs"])
        short = lines if len(lines) <= 200 else lines[:197].rsplit(" ", 1)[0] + "..."
        said = "".join(f'<div class="said"><b>{escape(who)}</b>{escape(line)}</div>' for who, line in item["pairs"])
        if item.get("res"):
            said += f'<p class="res">Ticket closed. (Resolution: {escape(item["res"])})</p>'
        url = f"{ORIGIN}/{folder}"
        html = template.substitute(
            title=escape(heading(item)), description=escape(short), url=url, own="ticket" if item.get("who") else "pair",
            image=f"{ORIGIN}/img/share/{slug}.jpg", style=style, footer=footer, social=social, analytics=umami_tag,
            date=day.strftime("%a, %b %d, %Y").replace(" 0", " "), said=said, caption=escape(item["caption"]),
            links=buttons, card=f"/img/{item['date']}-noon.webp", alt=escape(item["title"]),
            pager=pager_links(noons, at, lambda n: date.fromisoformat(n["date"]).strftime("%b %d").replace(" 0", " ")))
        (out / folder).mkdir(parents=True, exist_ok=True)
        (out / folder / "index.html").write_text(html, encoding="utf-8")
        urls.append(url)
        log.info("noon page: /%s", folder)
    return urls


def clip(text, limit=200):
    """Text short enough for a share card."""
    return text if len(text) <= limit else text[:limit - 3].rsplit(" ", 1)[0] + "..."


def cast_art(repo):
    """The poster drawing module from tools/, with Dr. Pat's sheet added for the Meet the cast page.
    The changes below last only for this build; tools/ is not edited."""
    sys.path.insert(0, str(repo / "tools"))
    import news_direction_b as look  # noqa: E402  (lives in the repo's tools folder)

    look.SHEET.setdefault("pat", "pat-reboot-reference-sheet-v2")
    look.CROP.setdefault(("pat", "calm"), (8, 8, 632, 950))  # top-left pose on the sheet
    look.CROP[("gloria", "calm")] = (140, 0, 800, 648)  # the poster crop flattens the top of the hair
    return look


def cast_panel(look, who, size, edge, mood="calm"):
    """One character, bottom-aligned on a light panel with a colored edge (the look of the January covers)."""
    width, height = size
    panel = Image.new("RGB", size, (236, 240, 248))
    art = look.cut(who, mood)
    # fit the panel, but a wide pose (Tyler's open hands) is trimmed at the sides before the face gets small
    scale = max(min((height - 16) / art.height, width * 1.3 / art.width), height * 0.7 / art.height)
    art = art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)
    panel.paste(art, ((width - art.width) // 2, height - art.height), art)
    ImageDraw.Draw(panel).rectangle((0, 0, width - 1, height - 1), outline=edge, width=5)
    return panel


def cast_share_image(repo, dest, who, series, badge, title, tagline):
    """1200x630 card drawn from the current character sheets: the customer and David left, title on the right."""
    look = cast_art(repo)
    img = look.background(1200, 630)
    pair = [(who, (255, 131, 49))] if who in look.SHEET and who != "david" else []
    pair.append(("david", look.GREEN))
    panel_width = 268 if len(pair) == 2 else 548
    for index, (key, edge) in enumerate(pair):
        left = 32 + index * (panel_width + 12)
        img.paste(cast_panel(look, key, (panel_width, 480), edge), (left, 96))
        look.text(img, left + panel_width / 2, 40, key.upper(), 40, look.WHITE, stroke=3, shadow=4, anchor="m")
    x, room = 624, 1200 - 624 - 36
    look.text(img, x, 46, "TICKET CLOSED:", 52, look.WHITE, stroke=2, shadow=5)
    size, lines = look.fit(series, room, 100, 80, 40, max_lines=1)
    look.text(img, x, 108, lines[0], size, look.GREEN, stroke=3, shadow=6)
    badge_width = look.width(badge, 40) + 40
    ImageDraw.Draw(img).rectangle((x, 212, x + badge_width, 270), fill=look.RED)
    look.text(img, x + 20, 217, badge, 40, look.WHITE)
    size, lines = look.fit(title.upper(), room, 220, 84, 34, max_lines=4, gap=1.08)
    for index, line in enumerate(lines):
        look.text(img, x, 304 + index * int(size * 1.08), line, size, look.WHITE, stroke=3, shadow=5)
    look.brush(img, x, x + room - 40, 540, 14)
    look.text(img, x, 566, tagline, 28, look.SUB, look.SEMI, shadow=3)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(dest, "JPEG", quality=88, optimize=True)


def write_post_pages(repo, out, items, links, style, footer, social, umami_tag):
    """One page per posted Daily News card or Reel (all of one kind, oldest first). Returns their addresses."""
    template = Template((SITE / "post.html").read_text(encoding="utf-8"))
    look = cast_art(repo)
    urls = []
    for at, item in enumerate(items):
        kind = item["kind"]
        folder = path_of(item)
        slug = folder.strip("/").replace("/", "-")
        day = date.fromisoformat(item["date"])
        stamp = short_date(day).upper()
        if kind == "news":
            name, series, tagline = "Daily News", "DAILY NEWS", "Read it at ticketcloseditmemes.com"
            cover, share_title = item["sources"][0], item["headline"]
            description = clip(" ".join(item["body"]).removeprefix("Satire from Ticket Closed: Daily News.").strip())
        else:
            series = f"{item['who'].upper()} VS. DAVID" if item["who"] else "REEL"
            name, tagline = "Reels", "Watch at ticketcloseditmemes.com"
            cover, share_title = item["source"], item["title"]
            description = clip(f"{item['line']} {item['ask']}".strip())
        dest = out / "img" / "share" / f"{slug}.jpg"
        # current art on the post itself, or a text-only Reel with no cast in it
        if look.active({"date": item["date"]}) or (kind == "reel" and not item["who"]):
            poster_share_image(repo, cover, dest, series, stamp, share_title, tagline)
        else:
            who = item["who"].lower()
            cast_share_image(repo, dest, who, series, stamp, share_title, tagline)
        url = f"{ORIGIN}/{folder}"
        if kind == "news":
            count = len(item["sources"])
            names = [f"{item['date']}-news.webp" if count == 1 else f"{item['date']}-news-{n}.webp"
                     for n in range(1, count + 1)]
            pictures = "".join(f'<img class="media" src="/img/{n}" alt="{escape(item["headline"])}, card {i} of {count}">'
                               for i, n in enumerate(names, 1))
            media = f'<div class="slides" tabindex="0">{pictures}</div>'
            text = "".join(f"<p>{escape(line)}</p>" for line in item["body"])
            if count > 1:
                text += f'<p class="sub">Swipe the card to see all {count}.</p>'
        else:
            media = (f'<video class="media tall" controls playsinline preload="none" '
                     f'poster="/img/{item["date"]}-reel.webp" src="/video/{item["date"]}-reel.mp4"></video>')
            pair = f"{item['who']} vs. David" if item["who"] else "Ticket Closed"
            text = (f'<div class="said"><b>{escape(pair)}</b>{escape(item["line"])}</div>'
                    f'<p>{escape(item["ask"])}</p>')
        recorded = links.get((item["date"], kind), {})
        buttons = "".join(f'<a class="btn" href="{escape(recorded[n])}" target="_blank" rel="noopener">{label} \u2197</a>'
                          for n, _, label in PLATFORMS if n in recorded)
        html = template.substitute(
            title=escape(heading(item)), description=escape(description), url=url,
            image=f"{ORIGIN}/img/share/{slug}.jpg", style=style, footer=footer, social=social, analytics=umami_tag,
            series=kind, name=name, date=day.strftime("%a, %b %d, %Y").replace(" 0", " "), text=text, media=media,
            links=buttons, newscur=' aria-current="page"' if kind == "news" else "",
            reelcur=' aria-current="page"' if kind == "reel" else "",
            pager=pager_links(items, at, lambda o: date.fromisoformat(o["date"]).strftime("%b %d").replace(" 0", " ")))
        (out / folder).mkdir(parents=True, exist_ok=True)
        (out / folder / "index.html").write_text(html, encoding="utf-8")
        urls.append(url)
        log.info("%s page: /%s", kind, folder)
    return urls


def write_cast_page(repo, out, style, footer, umami_tag):
    """/cast/: who David and the recurring customers are, drawn from the current character sheets."""
    look = cast_art(repo)
    (out / "img" / "cast").mkdir(parents=True, exist_ok=True)
    everyone, sections = [], []
    for title, intro, members in CAST:
        cards = []
        for key, name, line, ticket in members:
            edge = look.GREEN if key == "david" else (0, 94, 255) if key == "pat" else (255, 131, 49)
            mood = CAST_POSES.get(key, "calm")
            cast_panel(look, key, (480, 520), edge, mood).save(out / "img" / "cast" / f"{key}.webp", "WEBP",
                                                              quality=82, method=6)
            everyone.append((key, edge, mood))
            usual = f"<small>Usual ticket: {escape(ticket)}</small>" if ticket else ""
            cards.append(f'<div class="member"><img src="/img/cast/{key}.webp" width="480" height="520" '
                         f'alt="{escape(name)}"><h3>{escape(name)}</h3><p>{escape(line)}</p>{usual}</div>')
        lead = f'<p class="sub">{escape(intro)}</p>' if intro else ""
        sections.append(f'<h2>{escape(title)}</h2>{lead}<div class="cast">{"".join(cards)}</div>')
    share = look.background(1200, 630)
    look.text(share, 600, 34, "TICKET CLOSED:", 66, look.WHITE, stroke=2, shadow=6, anchor="m")
    look.text(share, 600, 108, "MEET THE CAST", 120, look.GREEN, stroke=3, shadow=8, anchor="m")
    width = (1200 - 40 - 8 * (len(everyone) - 1)) // len(everyone)
    for index, (key, edge, mood) in enumerate(everyone):
        share.paste(cast_panel(look, key, (width, 300), edge, mood), (20 + index * (width + 8), 266))
    look.text(share, 600, 582, "ticketcloseditmemes.com", 34, look.SUB, look.SEMI, shadow=3, anchor="m")
    (out / "img" / "share").mkdir(parents=True, exist_ok=True)
    share.convert("RGB").save(out / "img" / "share" / "cast.jpg", "JPEG", quality=88, optimize=True)
    main = ('<h1>Meet the cast</h1><p class="sub">One help desk tech, one queue that never empties, and the people who '
            'keep filling it.</p>' + "".join(sections) +
            '<p class="links"><a class="btn" href="/submit/">Submit Your Worst IT Ticket</a>'
            '<a class="btn" href="/#chad">Watch CHAD vs. DAVID</a></p>')
    url = f"{ORIGIN}/cast/"
    html = Template((SITE / "page.html").read_text(encoding="utf-8")).substitute(
        title="Meet the Cast", description=escape("David, the help desk tech, and the customers who keep the queue full."),
        url=url, image=f"{ORIGIN}/img/share/cast.jpg", style=style, footer=footer, analytics=umami_tag,
        castcur=' aria-current="page"', submitcur="", main=main)
    (out / "cast").mkdir(parents=True, exist_ok=True)
    (out / "cast" / "index.html").write_text(html, encoding="utf-8")
    log.info("page: /cast/")
    return [url]


# Series name and picture shape for the cards on the 404 page (same shapes as card() in index.html).
CARD_LOOKS = {"news": ("Daily News", "4/5"), "noon": ("Noon Ticket", "1/1"), "fix": ("Fix of the Day", "4/5"),
              "reel": ("Reels", "9/16"), "chad": ("Chad vs. David", "9/16")}


def card_label(post):
    if post["kind"] == "fix":
        return f"Fix #{post['num']}: {post['title']}" if post["num"] else post["title"]
    if post["kind"] == "chad":
        return f"Episode {post['num']}: {post['title']}"
    if post["kind"] == "reel":
        return f"{post['who']} vs. David: {post['title']}" if post["who"] else post["title"]
    return post["title"]


def write_feed(out, fixes):
    """feed.xml: an RSS 2.0 feed of the newest Fix of the Day posts, newest first, each with its full text."""
    eastern = ZoneInfo("America/New_York")
    def clean(text):  # characters XML does not allow, then markup
        return escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text))
    items, newest = [], ""
    for fix in sorted(fixes, key=lambda f: f["date"], reverse=True)[:FEED_ITEMS]:
        url = f"{ORIGIN}/{path_of(fix)}"
        when = format_datetime(datetime.fromisoformat(f"{fix['date']}T14:00").replace(tzinfo=eastern))  # posts at 2 PM ET
        newest = newest or when
        why = fix["why"][:1].upper() + fix["why"][1:]
        body = (f'<p>{escape(fix["summary"])}</p><p>{escape(fix["runin"])}:</p><pre><code>{escape(fix["code"])}</code></pre>'
                f'<p><strong>Heads up:</strong> {escape(fix["warn"])}</p>'
                f'<p><strong>Why it works:</strong> {escape(why)}</p>'
                f'<p>Commands were reviewed, not run on a live PC.</p>'
                f'<p><a href="{url}">See the card at ticketcloseditmemes.com</a></p>')
        tags = "".join(f"<category>{clean(tag)}</category>" for tag in fix["tags"])
        items.append(f"  <item>\n    <title>{clean(heading(fix))}</title>\n    <link>{url}</link>\n"
                     f'    <guid isPermaLink="true">{url}</guid>\n    <pubDate>{when}</pubDate>\n'
                     f"    {tags}\n    <description>{clean(body)}</description>\n  </item>\n")
    built = f"  <lastBuildDate>{newest}</lastBuildDate>\n" if newest else ""
    (out / "feed.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n<channel>\n'
        "  <title>Ticket Closed: Fix of the Day</title>\n"
        f"  <link>{ORIGIN}/</link>\n"
        f'  <atom:link href="{ORIGIN}/feed.xml" rel="self" type="application/rss+xml"/>\n'
        "  <description>One command, what to watch for, and why it works. A new fix every day from Ticket Closed: "
        "IT Memes.</description>\n  <language>en-us</language>\n"
        f"{built}{''.join(items)}</channel>\n</rss>\n", encoding="utf-8")
    log.info("feed: /feed.xml, %d fixes", len(items))


def write_not_found(out, latest, style, footer, social, umami_tag):
    """404.html, which GitHub Pages serves for any missing address, so every link in it starts at the root."""
    cards = []
    for post in latest:
        series, ratio = CARD_LOOKS[post["kind"]]
        href = "/" + (post.get("page") or f"#{post['kind']}-{post['date']}")
        image = post["images"][0]
        image = image if image.startswith("https://") else "/" + image
        fit = "object-fit:cover;" if post.get("youtube") else ""
        when = date.fromisoformat(post["date"]).strftime("%b %d").replace(" 0", " ")
        cards.append(f'<a class="ticket" href="{escape(href)}"><span class="stub"><span>{series}</span><b>{when}</b></span>'
                     f'<img class="art" loading="lazy" style="{fit}aspect-ratio:{ratio}" src="{escape(image)}" alt="">'
                     f'<span class="name">{escape(card_label(post))}</span></a>')
    html = Template((SITE / "404.html").read_text(encoding="utf-8")).substitute(
        style=style, footer=footer, social=social, analytics=umami_tag,
        cards="".join(cards) or '<p class="sub">Nothing has been posted yet.</p>')
    (out / "404.html").write_text(html, encoding="utf-8")
    log.info("page: /404.html")


def page_parts(index_html):
    """The pieces of index.html every episode page reuses, so there is one place to edit them."""
    style = re.search(r"<style>.*?</style>", index_html, re.S)
    footer = re.search(r'<footer class="wrap">.*?</footer>', index_html, re.S)
    social = re.search(r'<div class="social" role="group".*?</div>', footer.group(0) if footer else "", re.S)
    if not (style and footer and social):
        raise ValueError("index.html is missing its style block or footer")
    return style.group(0), footer.group(0), social.group(0)


def picture_url(picture, video_id):
    """An episode picture as a root address: the one the build cut, or YouTube's thumbnail."""
    if not picture:
        return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
    return picture if picture.startswith("https://") else f"/{picture}"


def write_info_pages(out, style, footer, umami_tag):
    """The story form and the privacy page, wrapped in the same header and footer. Returns their addresses."""
    template = Template((SITE / "page.html").read_text(encoding="utf-8"))
    urls = []
    for folder, name, title, description in INFO_PAGES:
        url = f"{ORIGIN}/{folder}"
        html = template.substitute(
            title=escape(title), description=escape(description), url=url, style=style, footer=footer,
            image=f"{ORIGIN}/img/og-share.jpg", castcur="",
            analytics=umami_tag, submitcur=' aria-current="page"' if folder == "submit/" else "",
            main=(SITE / "pages" / name).read_text(encoding="utf-8").strip())
        (out / folder).mkdir(parents=True, exist_ok=True)
        (out / folder / "index.html").write_text(html, encoding="utf-8")
        urls.append(url)
        log.info("page: /%s", folder)
    return urls


def write_pages(repo, out, items, links, umami_tag, fixes=(), noons=(), news=(), reels=(), latest=()):
    """Write every post page, the cast, info and 404 pages and sitemap.xml. Returns the page addresses."""
    template = Template((SITE / "episode.html").read_text(encoding="utf-8"))
    style, footer, social = page_parts((SITE / "index.html").read_text(encoding="utf-8"))
    ordered = sorted(items, key=lambda i: (i["kind"] != "chad", i["date"]))
    urls = []
    for item in ordered:
        series = [i for i in ordered if i["kind"] == item["kind"]]  # each series pages separately
        at = series.index(item)
        folder = path_of(item)
        slug = folder.strip("/").replace("/", "-")
        share_image(repo, item, out / "img" / "share" / f"{slug}.jpg")
        recorded = dict(links.get((item["date"], item["kind"]), {}))
        recorded.setdefault("YouTube", watch_url(item))
        buttons = "".join(f'<a class="btn" href="{escape(recorded[name])}" target="_blank" rel="noopener">{text} \u2197</a>'
                          for name, _, text in PLATFORMS if name in recorded)
        url = f"{ORIGIN}/{folder}"
        html = template.substitute(
            title=escape(heading(item)), description=escape(summary(item)), url=url,
            image=f"{ORIGIN}/img/share/{slug}.jpg", style=style, footer=footer, social=social, analytics=umami_tag,
            date=date.fromisoformat(item["date"]).strftime("%a, %b %d, %Y").replace(" 0", " "),
            video=item["youtube"], watch=escape(recorded["YouTube"]),
            picture=escape(picture_url(item.get("picture"), item["youtube"])), caption=escape(clean_caption(item["description"])),
            links=buttons,
            event="episode-play" if item["kind"] == "chad" else "recap-play",
            label=escape(f"Episode {item['num']}: {item['title']}" if item["kind"] == "chad" else item["title"]),
            pager=pager_links(series, at, lambda o: f"Episode {o['num']}" if o["kind"] == "chad" else o["short"]))
        (out / folder).mkdir(parents=True, exist_ok=True)
        (out / folder / "index.html").write_text(html, encoding="utf-8")
        urls.append(url)
        log.info("episode page: /%s", folder)
    urls += write_fix_pages(repo, out, list(fixes), links, style, footer, social, umami_tag)
    urls += write_noon_pages(repo, out, list(noons), links, style, footer, social, umami_tag)
    urls += write_post_pages(repo, out, list(news), links, style, footer, social, umami_tag)
    urls += write_post_pages(repo, out, list(reels), links, style, footer, social, umami_tag)
    # every post page so far, for the Random button
    paths = json.dumps([u.removeprefix(f"{ORIGIN}/") for u in urls], separators=(",", ":"))
    (out / "pages.js").write_text(f"window.TC_PAGES={paths};\n", encoding="utf-8")
    urls += write_cast_page(repo, out, style, footer, umami_tag)
    urls += write_info_pages(out, style, footer, umami_tag)
    write_not_found(out, latest, style, footer, social, umami_tag)  # not listed in the sitemap
    write_feed(out, list(fixes))
    entries = "".join(f"  <url><loc>{u}</loc></url>\n" for u in [f"{ORIGIN}/", *urls])
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                     f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{entries}</urlset>\n',
                                     encoding="utf-8")
    return urls
