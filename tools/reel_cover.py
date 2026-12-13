"""
Ticket Closed: Reel cover frames (manga "<NAME> vs. DAVID" look). Added 2026-12-07, version 1.1 (2026-12-13: character names in place of USER / IT).

One cover per daily Reel: <year>/<MM-Month>/daily-reel/YYYY-MM-DD_reel_cover.jpg (1080x1920 JPEG, under 8 MB).
Posting picks it up automatically when the file exists on main:
  - Instagram: cover_url on the REELS container (tools/ticketpost.py, and Windsor create_video_post cover_url).
  - Facebook: POST /{video_id}/thumbnails (is_preferred=true) after the Reel publishes (tools/ticketpost.py only;
    Windsor create_reel has no thumbnail option).

Safe zones (all text and faces stay readable in every crop):
  - Instagram profile grid crops the 9:16 cover to the centre 3:4 (y 240..1680). Title, characters, VS burst and
    stamp all sit inside y 260..1660.
  - Header band (y 0..240) and footer (y 1680..1920) only show in the full 9:16 view (Reels tab, FB).

Data: manga_data.py ENTRIES (title, customer, stamp, sfx). Characters as in manga_factory.py.
Run: python reel_cover.py <repo_root> <char_dir> [YYYY-MM-DD ...]          (char_dir also holds ticket_closed_logo.png)
     python reel_cover.py <repo_root> <char_dir> --from 2026-12-08 --to 2027-01-31
     add --sheet out.png to also write a contact sheet with the 3:4 grid crop marked.
"""
import argparse, math, os, random, sys
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import manga_factory as mf  # noqa: E402  (shared fonts, colors, portraits, screentone, speed lines, stamp)

W, H = 1080, 1920
GRID_TOP, GRID_BOT = 240, 1680          # Instagram 3:4 profile-grid crop of a 9:16 cover
YELLOW = (255, 214, 0)


def _seed(iso):
    return sum(ord(ch) * (i + 1) for i, ch in enumerate(iso))  # stable across runs (hash() is salted)


def burst(d, c, r_out, r_in, n, fill, outline=mf.INK, width=8, seed=3):
    rnd = random.Random(seed)
    cx, cy = c
    pts = []
    for i in range(n * 2):
        a = i / (n * 2) * 2 * math.pi - math.pi / 2
        r = (r_out if i % 2 == 0 else r_in) * rnd.uniform(0.92, 1.06)
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    d.polygon(pts, fill=outline)
    inner = [(cx + (x - cx) * 0.93, cy + (y - cy) * 0.93) for x, y in pts]
    d.polygon(inner, fill=fill)
    return pts


def shout_lines(d, text, max_w, max_h, start=150, min_sz=70, max_lines=3):
    """Largest bold size where the title fits in max_lines lines."""
    sz = start
    while sz >= min_sz:
        f = mf.F(sz)
        lines = mf.wrap(d, text, f, max_w)
        if len(lines) <= max_lines and len(lines) * (sz + 12) <= max_h and all(d.textlength(l, font=f) <= max_w for l in lines):
            return f, lines
        sz -= 4
    f = mf.F(min_sz)
    return f, mf.wrap(d, text, f, max_w)[:max_lines]


def render_cover(e, cust, dav, logo):
    img = mf.screentone((W, H), step=12, r=2.0, color=(20, 52, 120), bg=mf.NAVY)
    mf.speed_lines(img, (W // 2, 1150), count=130, color=(0, 12, 40), inner=300, seed=_seed(e["date"]) % 997)
    d = ImageDraw.Draw(img)

    # ---- header band (9:16 only) ----
    d.rectangle([0, 0, W, 232], fill=mf.NAVY)
    hf = mf.F(64)
    name = mf.cast_name(e)
    vs = name + " vs. DAVID"
    while d.textlength("TICKET CLOSED: ", font=hf) + d.textlength(vs, font=hf) > W - 80 and hf.size > 36:
        hf = mf.F(hf.size - 2)
    tw = d.textlength("TICKET CLOSED: ", font=hf) + d.textlength(vs, font=hf)
    x0 = (W - tw) / 2
    hy = 70 + (64 - hf.size) // 2
    d.text((x0, hy), "TICKET CLOSED: ", font=hf, fill="white")
    d.text((x0 + d.textlength("TICKET CLOSED: ", font=hf), hy), vs, font=hf, fill=mf.GREEN)
    d.rectangle([0, 226, W, 232], fill=mf.GREEN)

    # ---- red tag (inside grid crop) ----
    tf = mf.F(40)
    tag = "TONIGHT'S TICKET"
    tw = d.textlength(tag, font=tf)
    d.rectangle([(W - tw) / 2 - 28, 278, (W + tw) / 2 + 28, 278 + tf.size + 26], fill=mf.RED, outline="white", width=3)
    d.text((W / 2, 291), tag, font=tf, fill="white", anchor="ma")

    # ---- title shout (inside grid crop) ----
    title = e["title"].upper().replace('"', "").replace("“", "").replace("”", "")
    f, lines = shout_lines(d, title, W - 120, 430)
    lh = f.size + 12
    yy = 360 + (430 - lh * len(lines)) / 2
    for i, ln in enumerate(lines):
        d.text((W / 2, yy), ln, font=f, fill=(mf.GREEN if i == len(lines) - 1 and len(lines) > 1 else "white"),
               stroke_width=12, stroke_fill=mf.INK, anchor="ma")
        yy += lh

    # ---- face-off: customer left, David right ----
    ch_h = 760
    base = 1600
    c = cust.resize((int(cust.width * ch_h / cust.height), ch_h), Image.LANCZOS)
    v = dav.resize((int(dav.width * ch_h / dav.height), ch_h), Image.LANCZOS)
    c = c.crop((0, 0, min(c.width, 600), ch_h))
    v = v.crop((max(0, v.width - 600), 0, v.width, ch_h))
    # white manga glow behind characters so they pop off the navy
    for im_, x in ((c, -40), (v, W - v.width + 40)):
        a = im_.split()[3].point(lambda p: 255 if p > 40 else 0)
        glow = Image.new("RGBA", im_.size, (255, 255, 255, 255))
        m = a.filter(ImageFilter.MaxFilter(17))
        img.paste(Image.new("RGB", im_.size, mf.INK), (x, base - ch_h), m)
        m2 = a.filter(ImageFilter.MaxFilter(9))
        img.paste(glow.convert("RGB"), (x, base - ch_h), m2)
        img.paste(im_, (x, base - ch_h), im_)
    d = ImageDraw.Draw(img)
    # labels
    lf = mf.F(34)
    mf.caption_box(d, (40, base - ch_h + 10), name, lf, mf.ORANGE)
    lw = d.textlength("DAVID", font=lf) + 36
    mf.caption_box(d, (W - 40 - lw, base - ch_h + 10), "DAVID", lf, mf.GREEN)

    # ---- VS burst ----
    burst(d, (W // 2, 1130), 150, 98, 12, YELLOW, seed=_seed(e["date"]) % 101)
    d.text((W // 2, 1130), "VS.", font=mf.F(104, italic=True), fill=mf.RED, stroke_width=8, stroke_fill=mf.INK, anchor="mm")

    # ---- sfx (optional, small, under title) ----
    if e.get("sfx"):
        sf = mf.F(48, italic=True)
        d.text((W // 2, 860), e["sfx"], font=sf, fill="white", stroke_width=6, stroke_fill=mf.INK, anchor="ma")

    # ---- stamp (inside grid crop) ----
    flat = mf.stamp("TICKET CLOSED", e.get("stamp", "RESOLVED"), s=0.9, angle=0)
    plate = Image.new("RGBA", flat.size, (0, 0, 0, 0))
    ImageDraw.Draw(plate).rounded_rectangle([14, 14, flat.width - 14, flat.height - 14], 26, fill=mf.NAVY + (240,))
    plate.alpha_composite(flat)
    st = plate.rotate(-6, expand=True, resample=Image.BICUBIC)   # navy plate keeps the green stamp readable on clothes
    img.paste(st, ((W - st.width) // 2, GRID_BOT - st.height - 6), st)

    # ---- footer (9:16 only) ----
    d = ImageDraw.Draw(img)
    d.rectangle([0, GRID_BOT + 8, W, H], fill=mf.NAVY)
    d.rectangle([0, GRID_BOT + 8, W, GRID_BOT + 14], fill=mf.GREEN)
    ls = 150
    img.paste(logo.resize((ls, ls), Image.LANCZOS), (48, GRID_BOT + 50))
    d.text((48 + ls + 24, GRID_BOT + 80), "TICKET CLOSED: IT MEMES", font=mf.F(44), fill="white")
    d.text((48 + ls + 24, GRID_BOT + 140), "Watch to the end. Follow for daily IT memes!", font=mf.F(28, False), fill=mf.MUTED)
    return img


def cover_path(root, iso):
    return os.path.join(mf.month_dir(root, iso), "daily-reel", f"{iso}_reel_cover.jpg")


def save_jpeg(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, "JPEG", quality=90, optimize=True, progressive=False)
    assert os.path.getsize(path) < 8 * 1024 * 1024, path


def contact_sheet(paths, out, cols=8):
    th_w, th_h = 216, 384
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (th_w + 8) + 8, rows * (th_h + 34) + 8), (24, 24, 30))
    d = ImageDraw.Draw(sheet)
    for k, p in enumerate(paths):
        x, y = 8 + (k % cols) * (th_w + 8), 8 + (k // cols) * (th_h + 34)
        sheet.paste(Image.open(p).resize((th_w, th_h), Image.LANCZOS), (x, y))
        gy0, gy1 = y + int(GRID_TOP * th_h / H), y + int(GRID_BOT * th_h / H)
        d.rectangle([x, gy0, x + th_w - 1, gy1], outline=(255, 214, 0), width=2)
        d.text((x + 4, y + th_h + 6), os.path.basename(p)[:10], font=mf.F(18, False), fill="white")
    sheet.save(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build Reel cover JPGs from manga_data.py")
    ap.add_argument("root"); ap.add_argument("char_dir"); ap.add_argument("dates", nargs="*")
    ap.add_argument("--from", dest="d_from"); ap.add_argument("--to", dest="d_to")
    ap.add_argument("--sheet"); ap.add_argument("--force", action="store_true", help="overwrite existing covers")
    a = ap.parse_args(argv)
    from manga_data import ENTRIES
    logo = Image.open(os.path.join(a.char_dir, "ticket_closed_logo.png")).convert("RGB")
    dav = mf.portrait("david", a.char_dir)
    built = []
    for e in ENTRIES:
        iso = e["date"]
        if a.dates and iso not in a.dates:
            continue
        if a.d_from and iso < a.d_from or a.d_to and iso > a.d_to:
            continue
        reel = os.path.join(mf.month_dir(a.root, iso), "daily-reel", f"{iso}_reel.mp4")
        if not os.path.exists(reel):
            print("skip (no reel)", iso); continue
        out = cover_path(a.root, iso)
        if os.path.exists(out) and not a.force:
            print("skip (exists)", iso); built.append(out); continue
        save_jpeg(render_cover(e, mf.portrait(e["customer"], a.char_dir), dav, logo), out)
        built.append(out)
        print("cover", iso, flush=True)
    if a.sheet and built:
        contact_sheet(built, a.sheet)
        print("sheet", a.sheet)


if __name__ == "__main__":
    main()
