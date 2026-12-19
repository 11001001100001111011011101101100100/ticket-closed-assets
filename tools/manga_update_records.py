"""Update the txt files, month schedule.csv rows and README notes after manga_factory.py rebuilt the memes/Reels.
Run from the repo root: python tools/manga_update_records.py .   Captions are not changed."""
import csv, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manga_data import ENTRIES
from manga_factory import month_dir

AUTO = "Auto-post via Windsor (Claude scheduled job)"


def fix_txt(path, repl):
    s = open(path, encoding="utf-8").read()
    for pat, new in repl:
        s = re.sub(pat, new, s, count=1, flags=re.M)
    open(path, "w", encoding="utf-8", newline="\n").write(s)


def main(root):
    first, last = ENTRIES[0]["date"], ENTRIES[-1]["date"]
    for e in ENTRIES:
        iso, md = e["date"], month_dir(root, e["date"])
        style = f"STYLE: manga USER vs. IT (tools/manga_factory.py + manga_data.py), customer {e['customer']}, rebuilt 2026-12-04"
        fix_txt(os.path.join(md, "daily-meme", f"{iso}_meme.txt"), [
            (r"^IMAGE: .*$", f"IMAGE: {iso}_meme.jpg (1080x1350, 4:5), PNG master {iso}_meme.png"),
            (r"^SOURCE FILE: .*\n", ""),
            (r"^STYLE: .*\n", ""),
            (r"^(POST TIME: .*)$", r"\1\n" + style + "\nPOSTING: " + AUTO + ", 12:03 PM ET"),
            (r"^POSTING: .*\n(?=POSTING: )", ""),
        ])
        fix_txt(os.path.join(md, "daily-reel", f"{iso}_reel.txt"), [
            (r"^VIDEO: .*$", f"VIDEO: {iso}_reel.mp4 (1080x1920, about 11 s, original built-in sound: Ticket Closed intro/outro sting + effects)"),
            (r"^SOURCE FILE: .*\n", ""),
            (r"^STYLE: .*\n", ""),
            (r"^(POST TIME: .*)$", r"\1\n" + style + "\nPOSTING: " + AUTO + ", Instagram create_video_post + Facebook create_reel"),
            (r"^POSTING: .*\n(?=POSTING: )", ""),
        ])
    # 12/19/2026: new-format Reels (golive.is_new) get the PINNED COMMENT block (the closing question repeated)
    from golive import is_new
    import pinned_comment as pc
    for e in ENTRIES:
        if is_new("reel", e["date"]):
            pc.write_day(root, "reel", e["date"], pc.for_question(e["q"]))
        # schedule.csv per month touched
    months = sorted({month_dir(root, e["date"]) for e in ENTRIES})
    for md in months:
        p = os.path.join(md, "schedule.csv")
        rows = list(csv.reader(open(p, encoding="utf-8-sig")))
        head, body = rows[0], rows[1:]
        for r in body:
            iso, slot = r[0], r[3]
            if not (first <= iso <= last) or slot not in ("Photo meme", "Reel", "Fix of the Day"):
                continue
            if r[8].startswith("Posted") or r[8].startswith("POSTED"):
                continue
            r[8] = r[9] = AUTO
            note = "Manga USER vs. IT, rebuilt 2026-12-04" if slot != "Fix of the Day" else "Meta scheduler retired 2026-12-04"
            r[10] = (r[10] + "; " if r[10] else "") + note if note not in r[10] else r[10]
        with open(p, "w", encoding="utf-8-sig", newline="") as fh:
            csv.writer(fh).writerows([head] + body)
    print("records ok", first, last)


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "."))
