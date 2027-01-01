#!/usr/bin/env python3
"""
ScriptName: carousel_video.py
Author: David
CreatedDate: 01/01/2027
LastModified: 01/01/2027
Version: 1.0
Description: On a Daily News carousel day, makes the TikTok video version of the carousel: a 1080x1920 mp4 with the
             cards in order (4 s each, clean cuts, series sound), the day's _news.mp4 and _news.txt, and the
             6:30 AM Daily News row in the month's tiktok.csv. Facebook and Instagram still post the carousel
             (TicketPost reads <date>_news-carousel.txt first). Posts nothing itself.
Tags: tiktok, daily-news, carousel, ffmpeg
Requires: Python 3.8+, Pillow, numpy, ffmpeg (same as news_to_video.py)
RemoteExecution: No (run by the 6 AM build)
GUIIntegration: No

  python tools/carousel_video.py <repo root> [YYYY-MM-DD]           build (default date: today, Eastern time)
  python tools/carousel_video.py <repo root> [YYYY-MM-DD] --check   verify the video, txt and row; builds nothing
Exit 0 = done, or not a carousel day. Exit 1 = something is missing: report it, never let it pass silently.
Existing _news.mp4 / _news.txt files and an existing row are never overwritten.
"""
import argparse, csv, datetime as dt, io, os, re, shutil, subprocess, sys, tempfile

CARD_SECONDS = 4.0
FPS = 30
SATIRE = "Satire from Ticket Closed: Daily News."
FOOTER = 130                                    # bold-look footer height on a 1080x1350 card
CAROUSEL_LINE = re.compile(r"^CAROUSEL:[ \t]*(\d{1,2})[ \t]*$", re.M)


def today_eastern():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("America/New_York")).date()
    except Exception:                           # no tz database: EST
        return (dt.datetime.utcnow() - dt.timedelta(hours=5)).date()


def paths(root, day):
    month = os.path.join(root, f"{day:%Y}", f"{day:%m}-{day:%B}")
    base = os.path.join(month, "daily-news", f"{day:%Y-%m-%d}_news")
    return {"carousel": base + "-carousel.txt", "mp4": base + ".mp4", "txt": base + ".txt",
            "csv": os.path.join(month, "tiktok.csv"), "base": base}


def read_text(path):
    with open(path, encoding="utf-8-sig") as fh:
        return fh.read().replace("\r\n", "\n")


def block(text, label):
    m = re.search(r"^" + label + r" CAPTION:\s*$", text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    end = re.search(r"^((FB|IG) CAPTION:|POST STATUS:|PINNED COMMENT:)", rest, re.M)
    return (rest[:end.start()] if end else rest).strip()


def news_caption(caption):
    """The carousel caption with the satire line and #Satire every Daily News caption carries."""
    lines = caption.rstrip().split("\n")
    tags = lines.pop() if lines and lines[-1].lstrip().startswith("#") else ""
    body = "\n".join(lines).rstrip()
    if SATIRE not in body:
        body += "\n\n" + SATIRE
    if "#satire" not in tags.lower():
        tags = ("#Satire " + tags).strip()
    return body + "\n\n" + tags


def load_carousel(p):
    text = read_text(p["carousel"])
    m = CAROUSEL_LINE.search(text)
    n = int(m.group(1)) if m else 0
    if not 2 <= n <= 10:
        raise ValueError("the carousel file needs a line 'CAROUSEL: N' with N from 2 to 10")
    cards = [f"{p['base']}-{i}.jpg" for i in range(1, n + 1)]
    missing = [os.path.basename(c) for c in cards if not os.path.isfile(c)]
    if missing:
        raise ValueError("cards not in the repo: " + ", ".join(missing))
    caps = {k: block(text, k) for k in ("FB", "IG")}
    if not all(caps.values()):
        raise ValueError("the carousel file needs FB CAPTION and IG CAPTION")
    head = re.search(r"^HEADLINE:\s*(.+)$", text, re.M)
    return cards, caps, head.group(1).strip() if head else "DAILY NEWS CAROUSEL"


def build_video(root, cards, out_mp4):
    sys.path.insert(0, os.path.join(root, "tools"))
    from PIL import Image
    import news_direction_b as nb
    import news_to_video as nv
    import reel_audio as ra
    total = CARD_SECONDS * len(cards)
    tmp = tempfile.mkdtemp(prefix="tc_carousel_")
    try:
        args = ["ffmpeg", "-nostdin", "-v", "error", "-y"]
        for i, path in enumerate(cards):
            card = Image.open(path).convert("RGB")
            if card.size == (1080, 1350):       # same footer on every card: drops "SWIPE", keeps "Satire."
                nb.bottom_strip(card, FOOTER)
            frame = os.path.join(tmp, f"f{i}.png")
            nv.frame_with_card(card).save(frame)
            args += ["-loop", "1", "-framerate", str(FPS), "-t", str(CARD_SECONDS), "-i", frame]
        cuts = tuple(CARD_SECONDS * i for i in range(1, len(cards)))
        wav = os.path.join(tmp, "a.wav")
        ra.save(wav, ra.reel_mix(total, panel_times=cuts, stamp_at=cuts[-1], end_at=total - 2.5))
        joined = "".join(f"[{i}:v]" for i in range(len(cards)))
        args += ["-i", wav, "-filter_complex", f"{joined}concat=n={len(cards)}:v=1:a=0,format=yuv420p[out]",
                 "-map", "[out]", "-map", f"{len(cards)}:a", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium",
                 "-crf", "21", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
                 os.path.join(tmp, "out.mp4")]
        subprocess.run(args, check=True, timeout=600)
        shutil.move(os.path.join(tmp, "out.mp4"), out_mp4)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def row_for(p, day):
    if not os.path.isfile(p["csv"]):
        return None
    with open(p["csv"], encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("Date") == f"{day:%Y-%m-%d}" and row.get("Slot") == "Daily News":
                return row
    return None


def add_row(root, p, day):
    """Append the day's 6:30 AM row, shaped like tiktok_news_row.py's. Appending keeps every other row byte for byte
    (other rows may carry unquoted commas that a rewrite would cut)."""
    if row_for(p, day) is not None:
        return "exists"
    sys.path.insert(0, os.path.join(root, "tools"))
    import tiktok_news_row as tnr
    caption = tnr.tiktok_caption(tnr.ig_caption(read_text(p["txt"])))
    if len(caption) > tnr.TT_MAX:
        raise ValueError("TikTok caption is over 2,200 characters: shorten the carousel IG CAPTION")
    rel = os.path.relpath(p["mp4"], root).replace(os.sep, "/")
    values = {"Date": f"{day:%Y-%m-%d}", "Day": f"{day:%a}", "Time (ET)": tnr.POST_TIME, "Slot": "Daily News",
              "File": rel, "TikTok caption": caption, "TikTok status": "To post on TikTok",
              "Notes": f"repo video {tnr.RAW}{rel}; carousel video, added by carousel_video.py"}
    data = b""
    if os.path.isfile(p["csv"]):
        with open(p["csv"], "rb") as fh:
            data = fh.read()
    head = next(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")), None) if data else None
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    if head is None:
        head = tnr.COLS
        writer.writerow(head)
        data = "\ufeff".encode("utf-8")
    elif not data.endswith(b"\n"):
        out.write("\r\n")
    writer.writerow([values.get(name.strip(), "") for name in head])
    with open(p["csv"] + ".tmp", "wb") as fh:
        fh.write(data + out.getvalue().encode("utf-8"))
    os.replace(p["csv"] + ".tmp", p["csv"])
    return "added: To post on TikTok"


def problems(p, day, cards):
    """Reasons TikTok would not get this carousel day's video; empty = all there."""
    out = []
    if not os.path.isfile(p["mp4"]):
        out.append("no _news.mp4")
    else:
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                                "-of", "csv=p=0", p["mp4"]], capture_output=True, text=True, timeout=60).stdout.split()
        if "video,1080,1920" not in probe or not any(x.startswith("audio") for x in probe):
            out.append("_news.mp4 is not a 1080x1920 video with sound")
        elif abs(float(probe[-1]) - CARD_SECONDS * len(cards)) > 0.2:
            out.append(f"_news.mp4 is {float(probe[-1]):.1f} s, expected {CARD_SECONDS * len(cards):.0f} s")
    if not os.path.isfile(p["txt"]):
        out.append("no _news.txt")
    row = row_for(p, day)
    if row is None:
        out.append("no Daily News row in tiktok.csv")
    else:
        status = (row.get("TikTok status") or "").strip().lower()
        if not status.startswith(("to post", "posted", "posting", "scheduled", "retry")):
            out.append(f"tiktok.csv row will not post: status '{row.get('TikTok status')}'")
    return out


def main(argv=None):
    cli = argparse.ArgumentParser(description="TikTok video for a Daily News carousel day.")
    cli.add_argument("root")
    cli.add_argument("date", nargs="?", type=dt.date.fromisoformat)
    cli.add_argument("--check", action="store_true")
    a = cli.parse_args(argv)
    day = a.date or today_eastern()
    root = os.path.abspath(a.root)
    p = paths(root, day)
    if not os.path.isfile(p["carousel"]):
        print(f"{day}: not a carousel day, nothing to do")
        return 0
    try:
        cards, caps, headline = load_carousel(p)
        if not a.check:
            if not os.path.isfile(p["mp4"]):
                build_video(root, cards, p["mp4"])
                print(f"{day}: built {os.path.basename(p['mp4'])} from {len(cards)} cards")
            if not os.path.isfile(p["txt"]):
                with open(p["txt"], "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(f"DATE: {day:%Y-%m-%d}\n"
                             f"FORMAT: 1080x1920 video (tools/carousel_video.py) from the {len(cards)}-card carousel\n"
                             f"HEADLINE: {headline}\n\n"
                             f"FB CAPTION:\n{news_caption(caps['FB'])}\n\n"
                             f"IG CAPTION:\n{news_caption(caps['IG'])}\n\n"
                             "POST STATUS: Facebook and Instagram post the carousel; this video is for TikTok\n")
                print(f"{day}: wrote {os.path.basename(p['txt'])}")
            print(f"{day}: tiktok.csv row {add_row(root, p, day)}")
        bad = problems(p, day, cards)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        bad = [str(error)]
    if bad:
        print(f"CAROUSEL TIKTOK MISSING for {day}: " + "; ".join(bad), file=sys.stderr)
        return 1
    print(f"{day}: carousel TikTok video, txt and row are all there")
    return 0


if __name__ == "__main__":
    sys.exit(main())
