"""
Ticket Closed: Windows vs Linux REVIEW set builder (2026-12-10). Same manga "USER vs. IT" look as noon_factory.py
(manga_factory.build_meme, 1080x1350). Writes ONLY to review/windows-vs-linux/ (WL-0N_meme.png|jpg|txt + contact sheet).
Does NOT touch any month tree or schedule.csv; nothing here is scheduled or posted.
Run: python tools/winlinux_factory.py <repo_root> <char_dir>
<char_dir> holds <key>_character.png/PNG for the cast + ticket_closed_logo.png (same as manga_factory.py).
"""
import datetime, os, sys
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import manga_factory as mf  # noqa: E402
from winlinux_data import WINLINUX  # noqa: E402


def caption(e):
    return f"{e['hook']}\n\n{e['q']} 👇 Follow for daily IT memes!\n\n{e['tags']}"


def write_txt(path, e, built):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"TICKET CLOSED: IT MEMES - REVIEW DRAFT {e['id']} (Windows vs Linux set)\n"
                f"STATUS: NOT SCHEDULED, NOT POSTED (built {built} for David's review)\n"
                f"STYLE: manga USER vs. IT (tools/winlinux_factory.py + winlinux_data.py), customer {e['customer']}\n"
                f"TOPIC: {e['title']} | JOKE ENGINE: {e['engine']}\n"
                f"IMAGE: {e['id']}_meme.jpg (1080x1350, 4:5), PNG master {e['id']}_meme.png\n\n"
                f"CAPTION (Facebook and Instagram):\n{caption(e)}\n")


def contact_sheet(paths, out, cols=3, tw=540):
    th = int(tw * 1350 / 1080)
    rows = (len(paths) + cols - 1) // cols
    pad, head = 20, 90
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, head + rows * (th + pad) + pad), mf.NAVY)
    d = ImageDraw.Draw(sheet)
    d.text((pad, 28), "WINDOWS vs LINUX - REVIEW SET (not scheduled)", font=mf.F(40), fill="white")
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)
        x, y = pad + (i % cols) * (tw + pad), head + (i // cols) * (th + pad)
        sheet.paste(im, (x, y))
    sheet.save(out, quality=88, optimize=True)


if __name__ == "__main__":
    root, char_dir = sys.argv[1], sys.argv[2]
    built = datetime.date.today().isoformat()
    out_dir = os.path.join(root, "review", "windows-vs-linux")
    os.makedirs(out_dir, exist_ok=True)
    logo = Image.open(os.path.join(char_dir, "ticket_closed_logo.png")).convert("RGB")
    jpgs = []
    for e in WINLINUX:
        base = os.path.join(out_dir, e["id"] + "_meme")
        mf.build_meme(e, base + ".png", base + ".jpg", char_dir, logo)
        write_txt(base + ".txt", e, built)
        jpgs.append(base + ".jpg")
        print("built", e["id"], e["title"], flush=True)
    contact_sheet(jpgs, os.path.join(out_dir, "windows_vs_linux_contact.jpg"))
    print("contact sheet done")
