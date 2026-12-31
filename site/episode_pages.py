"""
ScriptName: episode_pages.py | Author: David | CreatedDate: 12/30/2026 | LastModified: 12/31/2026 | Version: 1.4
Description: Write one plain HTML page per CHAD vs. DAVID episode (/episode/N/), weekly recap (/recap/DATE/),
             Fix of the Day (/fix/DATE/) and Noon Ticket (/noon/DATE/),
             each with its own share tags in the served HTML, a 1200x630 share image, the sitemap, and the
             story form (/submit/) and privacy (/privacy/) pages from site/pages/, and the 404 page.
             Called by build_site.py --live. Style and footer come from index.html. Writes only inside --out.
Tags: ticket-closed, static-site, open-graph | Requires: Python 3.9+, Pillow, ffmpeg | RemoteExecution: No | GUIIntegration: No

[SYNAPSE]
{"ScriptName":"episode_pages.py",
 "Category":"Web",
 "Inputs":["repo","out","episodes","links","umami_tag","fixes","noons","latest"],
 "Outputs":["episode/N/index.html","recap/DATE/index.html","fix/DATE/index.html","noon/DATE/index.html","404.html","submit/index.html","privacy/index.html","img/share/*.jpg","sitemap.xml"],
 "Async":false,
 "Parallel":false,
 "PSVersion":"n/a (Python)",
 "GUIReady":false}
[/SYNAPSE]
"""
import csv
import io
import logging
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import date
from html import escape
from pathlib import Path
from string import Template

from PIL import Image, ImageDraw

SITE = Path(__file__).resolve().parent
INFO_PAGES = (
    ("submit/", "submit.html", "Submit Your Worst IT Ticket",
     "Send us the IT ticket that still haunts you. Keep it anonymous. A human reads every one."),
    ("privacy/", "privacy.html", "Privacy", "What the Ticket Closed story form collects and what it is for."),
)
ORIGIN = "https://ticketcloseditmemes.com"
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
                        kind = "recap" if "recap" in (row.get("Slot") or "").lower() else slot_kinds.get(row["Slot"])
                        for platform, hosts, _ in PLATFORMS:
                            if host in hosts:
                                found.setdefault((row["Date"], kind), {}).setdefault(platform, url)
    return found


def recap_title(row, day, episodes, previous):
    """'Weekly Recap — Episodes 1–8': the range the row names, else the episodes since the previous recap."""
    said = re.search(r"Episodes?\s*(\d+)\s*(?:-|\u2013|\u2014|to|through)\s*(\d+)",
                     f"{row.get('YouTube title') or ''} {row.get('YouTube description') or ''}", re.I)
    if said:
        first, last = int(said.group(1)), int(said.group(2))
    else:  # the recap day's own morning episode belongs to the next week
        numbers = [e["num"] for e in episodes if previous <= e["date"] < day]
        if not numbers:
            return "Weekly Recap"
        first, last = min(numbers), max(numbers)
    span = f"Episode {first}" if first == last else f"Episodes {first}\u2013{last}"
    return f"Weekly Recap \u2014 {span}"


def recaps(repo, months, episodes):
    """Posted weekly recaps that youtube.csv records with a video ID. Never numbered or counted as episodes."""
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
                if ("recap" in (row.get("Slot") or "").lower() and re.fullmatch(r"[\w-]{11}", video_id)
                        and (row.get("YouTube status") or "").upper().startswith("POSTED")
                        and re.fullmatch(r"\d{4}-\d{2}-\d{2}", row.get("Date") or "")):
                    rows.append((row["Date"], video_id, row))
    items, previous = [], ""
    for day, video_id, row in sorted(rows, key=lambda r: r[0]):
        if items and items[-1]["date"] == day:  # a page address is never reused
            continue
        items.append({"kind": "recap", "date": day, "youtube": video_id,
                      "title": recap_title(row, day, episodes, previous),
                      "description": row.get("YouTube description") or "", "source": repo / (row.get("File") or "missing")})
        previous = day
    return items


def path_of(item):
    if item["kind"] in ("fix", "noon"):
        return f"{item['kind']}/{item['date']}/"
    return f"episode/{item['num']}/" if item["kind"] == "chad" else f"recap/{item['date']}/"


def heading(item):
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


def key_frame(video):
    """One frame from the episode's own video, or None when the video is not in the repo or will not read."""
    if not video.is_file():
        return None
    with tempfile.TemporaryDirectory() as folder:
        shot = Path(folder) / "frame.png"
        for seconds in ("8", "1"):  # 8s is past the title overlay; 1s covers a very short clip
            try:  # one unreadable video must not stop the whole site from rebuilding
                subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", seconds, "-i", str(video),
                                "-frames:v", "1", str(shot)], check=True, timeout=120)
            except subprocess.SubprocessError as error:
                log.warning("no frame from %s: %s", video.name, error)
                return None
            if shot.exists():
                with Image.open(shot) as image:
                    return image.convert("RGB")
    return None


def youtube_frame(video_id):
    """The episode's YouTube thumbnail cropped to portrait, for an episode whose video is not in the repo."""
    for name in ("maxresdefault", "hqdefault"):
        try:
            with urllib.request.urlopen(f"https://i.ytimg.com/vi/{video_id}/{name}.jpg", timeout=20) as reply:
                image = Image.open(io.BytesIO(reply.read())).convert("RGB")
        except OSError as error:
            log.warning("thumbnail %s for %s: %s", name, video_id, error)
            continue
        width = min(image.width, round(image.height * 9 / 16))
        left = (image.width - width) // 2
        return image.crop((left, 0, left + width, image.height))
    return None


def share_image(repo, item, dest):
    """1200x630 card in the Direction B look: the episode's own frame on the left, its title on the right."""
    sys.path.insert(0, str(repo / "tools"))
    import news_direction_b as look  # noqa: E402  (lives in the repo's tools folder)

    img = look.background(1200, 630)
    frame = key_frame(item["source"]) or youtube_frame(item["youtube"])
    if frame:
        scaled = frame.resize((round(frame.width * 630 / frame.height), 630), Image.LANCZOS)
        width = min(scaled.width, 420)
        crop = (scaled.width - width) // 2
        img.paste(scaled.crop((crop, 0, crop + width, 630)), (0, 0))
        ImageDraw.Draw(img).rectangle((width, 0, width + 8, 630), fill=look.GREEN)
    else:  # no video and no thumbnail: David from the v2 character sheet (the news Chad is a different Chad)
        width = 420
        art = look.cut("david", "calm")
        art = art.resize((round(art.width * 520 / art.height), 520), Image.LANCZOS)
        img.paste(art, ((width - art.width) // 2, 630 - art.height), art)
    x, room = width + 44, 1200 - width - 80
    look.text(img, x, 46, "TICKET CLOSED:", 56, look.WHITE, stroke=2, shadow=5)
    look.text(img, x, 108, "CHAD VS. DAVID", 92, look.GREEN, stroke=3, shadow=6)
    badge = f"EPISODE {item['num']}" if item["kind"] == "chad" else "WEEKLY RECAP"
    badge_width = look.width(badge, 46) + 40
    ImageDraw.Draw(img).rectangle((x, 232, x + badge_width, 298), fill=look.RED)
    look.text(img, x + 20, 236, badge, 46, look.WHITE)
    title = item["title"]
    if item["kind"] == "recap":  # "Episodes 1-8", or the date when no range is known
        title = (title.partition("\u2014 ")[2].replace("\u2013", "-")
                 or date.fromisoformat(item["date"]).strftime("%B %d, %Y"))
    size, lines = look.fit(title.upper(), room, 180, 100, 44, max_lines=3, gap=1.08)
    for index, line in enumerate(lines):
        look.text(img, x, 330 + index * int(size * 1.08), line, size, look.WHITE, stroke=3, shadow=5)
    look.brush(img, x, x + room - 60, 540, 14)
    look.text(img, x, 566, "Watch at ticketcloseditmemes.com", 34, look.SUB, look.SEMI, shadow=3)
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


def pager_links(series, at, short_name):
    """Previous and next buttons within one series."""
    pager = []
    for step, label in ((-1, "\u2190 {}"), (1, "{} \u2192")):
        other = series[at + step] if 0 <= at + step < len(series) else None
        pager.append(f'<span><a class="btn" href="/{path_of(other)}">{escape(label.format(short_name(other)))}</a></span>'
                     if other else "<span></span>")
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
        poster_share_image(repo, item["source"], out / "img" / "share" / f"{slug}.jpg", "NOON TICKET",
                           day.strftime("%b %d, %Y").replace(" 0", " ").upper(), item["title"],
                           "Read more at ticketcloseditmemes.com")
        recorded = links.get((item["date"], "noon"), {})
        buttons = "".join(f'<a class="btn" href="{escape(recorded[name])}" target="_blank" rel="noopener">{text} \u2197</a>'
                          for name, _, text in PLATFORMS if name in recorded)
        lines = " / ".join(f"{who}: {line}" if who else line for who, line in item["pairs"])
        short = lines if len(lines) <= 200 else lines[:197].rsplit(" ", 1)[0] + "..."
        said = "".join(f'<div class="said"><b>{escape(who)}</b>{escape(line)}</div>' for who, line in item["pairs"])
        url = f"{ORIGIN}/{folder}"
        html = template.substitute(
            title=escape(heading(item)), description=escape(short), url=url,
            image=f"{ORIGIN}/img/share/{slug}.jpg", style=style, footer=footer, social=social, analytics=umami_tag,
            date=day.strftime("%a, %b %d, %Y").replace(" 0", " "), said=said, caption=escape(item["caption"]),
            links=buttons, card=f"/img/{item['date']}-noon.webp", alt=escape(item["title"]),
            pager=pager_links(noons, at, lambda n: date.fromisoformat(n["date"]).strftime("%b %d").replace(" 0", " ")))
        (out / folder).mkdir(parents=True, exist_ok=True)
        (out / folder / "index.html").write_text(html, encoding="utf-8")
        urls.append(url)
        log.info("noon page: /%s", folder)
    return urls


# Series name and picture shape for the cards on the 404 page (same shapes as card() in index.html).
CARD_LOOKS = {"news": ("Daily News", "4/5"), "noon": ("Noon Ticket", "1/1"), "fix": ("Fix of the Day", "4/5"),
              "reel": ("Reels", "9/16"), "chad": ("Chad vs. David", "9/16")}


def card_label(post):
    if post["kind"] == "fix":
        return f"Fix #{post['num']}: {post['title']}" if post["num"] else post["title"]
    if post["kind"] == "chad":
        return f"Episode {post['num']}: {post['title']}"
    if post["kind"] == "reel":
        return f"{post['who']} vs. David: {post['title']}"
    return post["title"]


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


def write_info_pages(out, style, footer, umami_tag):
    """The story form and the privacy page, wrapped in the same header and footer. Returns their addresses."""
    template = Template((SITE / "page.html").read_text(encoding="utf-8"))
    urls = []
    for folder, name, title, description in INFO_PAGES:
        url = f"{ORIGIN}/{folder}"
        html = template.substitute(
            title=escape(title), description=escape(description), url=url, style=style, footer=footer,
            analytics=umami_tag, current=' aria-current="page"' if folder == "submit/" else "",
            main=(SITE / "pages" / name).read_text(encoding="utf-8").strip())
        (out / folder).mkdir(parents=True, exist_ok=True)
        (out / folder / "index.html").write_text(html, encoding="utf-8")
        urls.append(url)
        log.info("page: /%s", folder)
    return urls


def write_pages(repo, out, items, links, umami_tag, fixes=(), noons=(), latest=()):
    """Write every episode, recap, fix and noon page, 404.html and sitemap.xml. Returns the page addresses."""
    template = Template((SITE / "episode.html").read_text(encoding="utf-8"))
    style, footer, social = page_parts((SITE / "index.html").read_text(encoding="utf-8"))
    ordered = sorted(items, key=lambda i: (i["kind"] != "chad", i["date"]))
    urls = []
    for item in ordered:
        series = [i for i in ordered if i["kind"] == item["kind"]]  # episodes and recaps page separately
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
            video=item["youtube"], watch=escape(recorded["YouTube"]), caption=escape(clean_caption(item["description"])),
            links=buttons,
            event="episode-play" if item["kind"] == "chad" else "recap-play",
            label=escape(f"Episode {item['num']}: {item['title']}" if item["kind"] == "chad" else item["title"]),
            pager=pager_links(series, at, lambda o: f"Episode {o['num']}" if o["kind"] == "chad"
                              else o["title"].replace("Weekly Recap \u2014 ", "Recap: ")))
        (out / folder).mkdir(parents=True, exist_ok=True)
        (out / folder / "index.html").write_text(html, encoding="utf-8")
        urls.append(url)
        log.info("episode page: /%s", folder)
    urls += write_fix_pages(repo, out, list(fixes), links, style, footer, social, umami_tag)
    urls += write_noon_pages(repo, out, list(noons), links, style, footer, social, umami_tag)
    urls += write_info_pages(out, style, footer, umami_tag)
    write_not_found(out, latest, style, footer, social, umami_tag)  # not listed in the sitemap
    entries = "".join(f"  <url><loc>{u}</loc></url>\n" for u in [f"{ORIGIN}/", *urls])
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                     f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{entries}</urlset>\n',
                                     encoding="utf-8")
    return urls
