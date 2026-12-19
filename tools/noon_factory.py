"""
Ticket Closed: 12 PM noon meme builder (new format, from 2026-12-10). The noon meme no longer repeats the 8 PM Reel scene.
Uses manga_factory.build_meme (same manga "USER vs. IT" look, 1080x1350) with entries from noon_data.py.
Writes, per date: <year>/<MM-Month>/daily-meme/YYYY-MM-DD_meme.png|jpg|txt and updates that month's schedule.csv
"Photo meme" row (captions + Notes; status columns untouched). Reels are NOT touched (they still come from manga_data.py).
Run from anywhere: python tools/noon_factory.py <repo_root> <char_dir> [YYYY-MM-DD ...]
<char_dir> holds <key>_character.png/PNG for the cast + ticket_closed_logo.png (same as manga_factory.py).
2026-12-13: add --video to also write YYYY-MM-DD_meme.mp4 (1080x1920, ~11 s, same animation and sound as the 8 PM
Reel, red tag "TODAY'S TICKET"). Without --video nothing changes.
"""
import csv, datetime, io, os, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import manga_factory as mf  # noqa: E402
from noon_data import NOON  # noqa: E402

NOTE = "Noon meme, new format (tools/noon_factory.py + noon_data.py), built {built}; replaces the old meme, 8 PM Reel unchanged"


def caption(e):
    return f"{e['hook']}\n\n{e['q']} 👇 Follow for daily IT memes!\n\n{e['tags']}"


def pinned(e):
    """12/19/2026: new-format memes (golive.is_new) get the PINNED COMMENT block (the closing question repeated)."""
    from golive import is_new
    if not is_new("meme", e["date"]):
        return ""
    import pinned_comment as pc
    return f"{pc.MARK}\n{pc.for_question(e['q'])}\n\n"


def write_txt(path, e, built):
    d = datetime.date.fromisoformat(e["date"])
    iso = e["date"]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"TICKET CLOSED: IT MEMES - PHOTO MEME - {iso} ({d.strftime('%A')})\n"
                f"POST TIME: 12:00 PM ET\n"
                f"STYLE: manga USER vs. IT, NEW noon format (tools/noon_factory.py + noon_data.py), customer {e['customer']}, built {built}\n"
                f"TOPIC: {e['title']}{' (' + e['src'] + ')' if e.get('src') else ''}\n"
                f"POSTING: Auto-post via Windsor (Claude scheduled job), 12:03 PM ET\n"
                f"IMAGE: {iso}_meme.jpg (1080x1350, 4:5), PNG master {iso}_meme.png\n\n")
        f.write(pinned(e) + f"CAPTION (Facebook and Instagram):\n{caption(e)}\n")


def update_csv(md, done, built):
    path = os.path.join(md, "schedule.csv")
    with open(path, encoding="utf-8-sig", newline="") as f:
        raw = f.read()
    rows = list(csv.reader(io.StringIO(raw)))
    hdr = rows[0]
    ci = {k: hdr.index(k) for k in ("Date", "Slot", "Facebook caption", "Instagram caption", "Notes")}
    hit = set()
    for r in rows[1:]:
        e = done.get(r[ci["Date"]])
        if e and r[ci["Slot"]] == "Photo meme":
            r[ci["Facebook caption"]] = r[ci["Instagram caption"]] = caption(e)
            r[ci["Notes"]] = NOTE.format(built=built)
            hit.add(e["date"])
    miss = set(done) - hit
    if miss:
        raise SystemExit(f"no Photo meme row in {path} for {sorted(miss)}")
    out = io.StringIO()
    csv.writer(out, lineterminator="\r\n" if "\r\n" in raw else "\n").writerows(rows)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        f.write(out.getvalue())


if __name__ == "__main__":
    video = "--video" in sys.argv
    argv = [a for a in sys.argv if a != "--video"]
    root, char_dir = argv[1], argv[2]
    only = set(argv[3:])
    built = datetime.date.today().isoformat()
    logo = Image.open(os.path.join(char_dir, "ticket_closed_logo.png")).convert("RGB")
    by_month = {}
    for e in NOON:
        if only and e["date"] not in only:
            continue
        md = mf.month_dir(root, e["date"])
        base = os.path.join(md, "daily-meme", e["date"] + "_meme")
        mf.build_meme(e, base + ".png", base + ".jpg", char_dir, logo)
        if video:
            mf.build_reel(e, base + ".mp4", char_dir, logo, tag_when="TODAY'S")
        write_txt(base + ".txt", e, built)
        by_month.setdefault(md, {})[e["date"]] = e
        print("built", e["date"], e["title"], flush=True)
    for md, done in by_month.items():
        update_csv(md, done, built)
