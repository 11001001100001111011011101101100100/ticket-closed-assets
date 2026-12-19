"""
Ticket Closed: build a TikTok upload pack (videos + captions + schedule) for a run of days, for TikTok Studio's
bulk upload and scheduler. Version 1.0 (12/12/2026). Python 3.8+ stdlib; calls fix_to_video.py (Pillow + ffmpeg).

Per day it takes, from the assets repo:
  Fix of the Day  daily-fix/D_fix.mp4 if it exists, otherwise makes one from daily-fix/D_fix.jpg  -> TikTok 1:45 PM ET
  8 PM Reel       daily-reel/D_reel.mp4 as is                                                     -> TikTok 7:45 PM ET
Both go up 15 minutes before the 2:00 PM and 8:00 PM Facebook/Instagram posts, so TikTok gets each one first.

  python tiktok_pack.py <repo root> <first date YYYY-MM-DD> <days> <out folder>

Writes only into <out folder>: the numbered .mp4 files, UPLOAD-LIST.txt (time + caption to paste for each video)
and tiktok.csv (one row per TikTok post, for tracking).
12/19/2026 (engagement item 4): when the day's txt has a "PINNED COMMENT:" block, UPLOAD-LIST.txt shows it under the
caption (to paste as the first comment after the video is live, then pin it, by hand) and tiktok.csv gets it in a
last "Pinned comment" column. Nothing is posted or pinned by this script. Reads the repo; never changes it, never posts anything.
"""
import csv, datetime as dt, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SLOTS = [  # slot, TikTok time ET, folder, video suffix, txt suffix
    ("Fix of the Day", "1:45 PM", "daily-fix", "_fix", "_fix.txt"),
    ("Reel", "7:45 PM", "daily-reel", "_reel", "_reel.txt"),
]
TT_TAGS = {"Fix of the Day": ["#TechTok", "#ITSupport", "#HelpDesk", "#FixOfTheDay"],  # + the fix's own topic tag
           "Reel": ["#TechTok", "#ITHumor", "#HelpDesk", "#SysAdmin", "#ITLife"]}


def month_dir(root, d):
    return os.path.join(root, f"{d:%Y}", f"{d:%m}-{d:%B}")


def block(text, start, stop=None):
    m = re.search(rf"^{start}\s*$", text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    if stop:
        s = re.search(rf"^{stop}\s*$", rest, re.M)
        rest = rest[:s.start()] if s else rest
    return rest.strip()


def pinned(txt):
    """The PINNED COMMENT block text (it sits before the caption blocks), or ''."""
    m = re.search(r"^PINNED COMMENT:\s*\n(.*?)(?:\n\s*\n|\Z)", txt, re.M | re.S)
    return m.group(1).strip() if m else ""


def tiktok_caption(slot, txt):
    """Short TikTok caption: hook line, one nudge, the question line, 5 hashtags. Max 2,200 chars (TikTok)."""
    src = (block(txt, "FACEBOOK CAPTION:", "INSTAGRAM CAPTION:") if slot == "Fix of the Day"
           else block(txt, r"CAPTION \(Facebook and Instagram\):"))
    lines = [l.strip() for l in src.splitlines() if l.strip()]
    if not lines:
        return ""
    hook = lines[0]
    question = next((l for l in lines[1:] if "👇" in l), "")
    question = re.sub(r"\s*Follow for daily IT (memes|fixes)!?\s*$", "", question).strip()
    parts = [hook]
    if slot == "Fix of the Day":
        parts.append("The command is on screen. Save this for the next ticket.")
    if question:
        parts.append(question)
    parts.append("Follow for a daily IT fix." if slot == "Fix of the Day" else "Follow for daily IT memes.")
    tags = list(TT_TAGS[slot])
    if slot == "Fix of the Day":  # first hashtag of the source caption is the fix's topic (#Winsock, #DiskSpace...)
        topic = re.findall(r"#[A-Za-z]\w*", src)   # 12/19/2026: skip "Fix #72" (a number, not a tag)
        if topic and topic[0] not in tags:
            tags.insert(1, topic[0])
    parts.append(" ".join(tags[:5]))
    return "\n\n".join(parts)[:2200]


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    root, first, days, out = sys.argv[1], dt.date.fromisoformat(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    if not 1 <= days <= 30:
        sys.exit("days must be 1 to 30 (TikTok Studio bulk upload takes up to 30 videos at once)")
    os.makedirs(out, exist_ok=True)
    rows, listing, n = [], [], 0
    for i in range(days):
        d = first + dt.timedelta(days=i)
        for slot, when, folder, suf, txtsuf in SLOTS:
            base = os.path.join(month_dir(root, d), folder, f"{d}{suf}")
            txt_path = os.path.join(month_dir(root, d), folder, f"{d}{txtsuf}")
            if not os.path.isfile(txt_path):
                print(f"skip {d} {slot}: no {os.path.basename(txt_path)}")
                continue
            txt = open(txt_path, encoding="utf-8-sig").read()
            n += 1
            name = f"{n:02d}_{d}_{'fix' if slot.startswith('Fix') else 'reel'}.mp4"
            dst = os.path.join(out, name)
            if os.path.isfile(base + ".mp4"):
                shutil.copyfile(base + ".mp4", dst)
                note = "repo video"
            elif os.path.isfile(base + ".jpg"):
                subprocess.run([sys.executable, os.path.join(HERE, "fix_to_video.py"), base + ".jpg", dst], check=True)
                note = "made from card"
            else:
                print(f"skip {d} {slot}: no video or card")
                n -= 1
                continue
            cap = tiktok_caption(slot, txt)
            pin = pinned(txt)
            rows.append([str(d), f"{d:%a}", when, slot, name, cap, "To schedule in TikTok Studio", note, pin])
            listing.append(f"=== {name}\nSchedule: {d:%a %m/%d/%Y} {when} ET\nCaption:\n{cap}\n"
                           + (f"Pinned comment (post it as the first comment once the video is live, then pin it):\n{pin}\n"
                              if pin else ""))
    with open(os.path.join(out, "UPLOAD-LIST.txt"), "w", encoding="utf-8") as f:
        f.write("TikTok Studio (desktop): Upload > select all the .mp4 files > for each one paste its caption, turn on\n"
                "Schedule, set the date and time below (your PC must be on Eastern time), then Schedule.\n\n")
        f.write("\n".join(listing))
    with open(os.path.join(out, "tiktok.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Day", "Time (ET)", "Slot", "File", "TikTok caption", "TikTok status", "Notes",
                    "Pinned comment"])
        w.writerows(rows)
    print(f"OK {len(rows)} videos -> {out}")


if __name__ == "__main__":
    main()
