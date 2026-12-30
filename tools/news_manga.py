"""
Ticket Closed: Daily News (6 AM), manga look, 1080x1350 (4:5). Pillow only. Approved by David 2026-12-04, used from 2026-12-05.
Reuses manga_factory.py helpers (screentone, speed lines, speech bubbles, caption boxes, stamp, portraits).

Layout: header "TICKET CLOSED: DAILY NEWS" (green) + red BREAKING NEWS tag, headline as a manga shout + sub line,
split scene panel (left: customer on white halftone + speed lines, right: David on navy halftone, diagonal gutter),
"EXPERT REACTION" quote strip, green TICKET CLOSED stamp + resolution line, footer.

Run: python news_manga.py <manga_dir> <char_dir> <logo_png> <out_png> [entry.json]
  manga_dir = folder with manga_factory.py (repo tools/); char_dir = folder with <key>_character.png|PNG for david + customer;
  logo_png = ticket_closed_logo.png (repo tools/); writes out_png and the same name as .jpg (quality 92).
  entry.json keys: dateline ("DEC 5"), headline, sub (<= ~70 chars), customer (brenda|chad|tyler|gloria|sam),
  customer_line, david_line (address the customer by character name, never Sir/Ma'am (David's rule, Dec 6 2026)), quote (<= ~45 chars), quote_by, stamp_sub (short, e.g. "PUSHED AGAIN"), res.
  Without entry.json it rebuilds the 2026-12-04 sample.
2026-12-13 (v1.1): panel labels show the character names (SAM / DAVID) in place of THE CUSTOMER / DAVID, IT
  (David's ask). Optional entry key "name" overrides the label. render(..., stage) draws the card part by part
  for news_to_video.py (0 headline only, 1 + customer panel, 2 + David panel, 3 = full card).
2026-12-30: entry dates 2027-01-01 and later use the owner-approved bold look with the v2 cast
(news_direction_b.py; art from characters/, fonts from tools/fonts/). Same command line, entry keys and output
files; char_dir and logo_png are not used for those dates. Older dates draw as before.
"""
import os, sys
from PIL import Image, ImageDraw

W, H = 1080, 1350
SCENE_T, SCENE_B = 340, 1000
LEFT = [(30, SCENE_T), (572, SCENE_T), (512, SCENE_B), (30, SCENE_B)]
RIGHT = [(594, SCENE_T), (1050, SCENE_T), (1050, SCENE_B), (534, SCENE_B)]


def mask(poly):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(poly, fill=255)
    return m


def render(mf, e, char_dir, logo, stage=3):
    """The card as a PIL image. stage 0 = header + headline with empty panels, 1 = + customer panel,
    2 = + David panel, 3 = full card (expert reaction, stamp, resolution)."""
    import news_direction_b as nb
    if nb.active(e):   # 2027-01-01 on: bold look, v2 cast
        return nb.card(e, stage)
    img = Image.new("RGB", (W, H), mf.NAVY)
    d = ImageDraw.Draw(img)
    # header + red BREAKING NEWS tag (with date)
    f1 = mf.F(52)
    d.text((40, 24), "TICKET CLOSED:", font=f1, fill="white")
    d.text((40 + d.textlength("TICKET CLOSED:", font=f1) + 14, 24), "DAILY NEWS", font=f1, fill=mf.GREEN)
    tf = mf.F(30, italic=True)
    tag = "BREAKING NEWS  //  " + e["dateline"]
    d.rectangle([0, 98, 40 + d.textlength(tag, font=tf) + 20, 98 + tf.size + 26], fill=mf.RED)
    d.text((26, 110), tag, font=tf, fill="white")
    # headline as a manga shout: shrink until headline + sub line fit above the scene
    sz = 50
    while True:
        hf = mf.F(sz, italic=True)
        lines = mf.wrap(d, e["headline"], hf, W - 90)
        if len(lines) * (sz + 8) + 36 <= SCENE_T - 168 - 8 or sz <= 28:
            break
        sz -= 2
    y = 168
    for ln in lines:
        d.text((40, y), ln, font=hf, fill="white", stroke_width=5, stroke_fill=mf.INK); y += hf.size + 8
    d.text((42, y + 4), e["sub"], font=mf.F(25, False), fill=mf.MUTED)

    # left panel: customer on white halftone + speed lines
    left = mf.screentone((W, H))
    mf.speed_lines(left, (250, SCENE_B - 200), count=90, color=(40, 44, 60), inner=230, seed=7)
    cust = mf.portrait(e["customer"], char_dir)
    ch = 420
    cv = cust.resize((int(cust.width * ch / cust.height), ch), Image.LANCZOS)
    cx = 30 - 10
    left.paste(cv, (cx, SCENE_B - ch + 10), cv)
    ld = ImageDraw.Draw(left)
    # tail points at the top of the head so the bubble never crosses the face
    mf.speech_bubble(ld, (46, SCENE_T + 70, 548, SCENE_T + 226), (cx + int(cv.width * 0.74), SCENE_B - ch + 70), e["customer_line"], 34)
    if stage >= 1:
        img.paste(left, (0, 0), mask(LEFT))
    else:
        ImageDraw.Draw(img).polygon(LEFT, fill=(8, 34, 92))

    # right panel: David on navy halftone + speed lines
    right = mf.screentone((W, H), step=12, r=2.0, color=(20, 52, 120), bg=mf.NAVY)
    mf.speed_lines(right, (840, SCENE_B - 200), count=110, color=(0, 12, 40), inner=220, seed=11)
    dav = mf.portrait("david", char_dir)
    dv = dav.resize((int(dav.width * ch / dav.height), ch), Image.LANCZOS)
    dx = 1050 - dv.width + 20
    right.paste(dv, (dx, SCENE_B - ch + 10), dv)
    rd = ImageDraw.Draw(right)
    mf.speech_bubble(rd, (556, SCENE_T + 70, 1042, SCENE_T + 226), (dx + int(dv.width * 0.28), SCENE_B - ch + 70), e["david_line"], 34)
    if stage >= 2:
        img.paste(right, (0, 0), mask(RIGHT))
    else:
        ImageDraw.Draw(img).polygon(RIGHT, fill=(8, 34, 92))

    d = ImageDraw.Draw(img)
    d.line(LEFT + [LEFT[0]], fill="white", width=7, joint="curve")
    d.line(RIGHT + [RIGHT[0]], fill="white", width=7, joint="curve")
    cb = mf.F(24)
    if stage >= 1:
        mf.caption_box(d, (48, SCENE_T + 16), mf.cast_name(e), cb, mf.ORANGE)
    if stage >= 2:
        mf.caption_box(d, (1032 - d.textlength("DAVID", font=cb) - 36, SCENE_T + 16), "DAVID", cb, mf.GREEN)

    if stage < 3:
        y0 = 1166
        d.rectangle([0, y0, W, 1262], fill=(0, 18, 55))
        _footer(mf, d, img, logo)
        return img

    # expert reaction strip
    ey = 1018
    mf.caption_box(d, (30, ey), "EXPERT REACTION", mf.F(22), mf.BLUE)
    qf = mf.F(32, italic=True)
    ql = mf.wrap(d, "“" + e["quote"] + "”", qf, W - 80)[:2]
    qy = ey + 58
    for ln in ql:
        d.text((40, qy), ln, font=qf, fill="white"); qy += qf.size + 6
    d.text((40, qy + 2), "— " + e["quote_by"], font=mf.F(22, False), fill=mf.MUTED)

    # stamp + resolution strip
    y0, y1 = 1166, 1262
    d.rectangle([0, y0, W, y1], fill=(0, 18, 55))
    st = mf.stamp("TICKET CLOSED", e["stamp_sub"], s=0.44, angle=-6)
    img.paste(st, (18, y0 + (y1 - y0 - st.height) // 2), st)
    d = ImageDraw.Draw(img)
    rf = mf.F(30)
    rl = mf.wrap(d, "Ticket closed. (Resolution: " + e["res"] + ".)", rf, W - st.width - 70)
    ry = (y0 + y1) / 2 - len(rl) * (rf.size + 8) / 2
    for ln in rl:
        d.text((st.width + 30, ry), ln, font=rf, fill="white"); ry += rf.size + 8

    _footer(mf, d, img, logo)
    return img


def _footer(mf, d, img, logo):
    fy = 1262
    ls = H - fy - 30
    img.paste(logo.resize((ls, ls), Image.LANCZOS), (40, fy + 15))
    d.text((40 + ls + 16, fy + (H - fy) / 2), "TICKET CLOSED: DAILY NEWS", font=mf.F(30), fill="white", anchor="lm")
    d.text((W - 40, fy + (H - fy) / 2), "Satire. Follow for daily IT news!", font=mf.F(22, False), fill=mf.MUTED, anchor="rm")


def build(mf, e, char_dir, logo, out_png):
    img = render(mf, e, char_dir, logo, 3)
    img.save(out_png, optimize=True)
    img.convert("RGB").save(out_png[:-4] + ".jpg", quality=92, optimize=True)
    return out_png


SAMPLE = dict(  # same content as the posted 2026-12-04 card, for a before/after comparison
    dateline="DEC 4",
    headline='GITHUB OFFICIALLY ENDORSES "HAVE YOU TRIED PUSHING IT AGAIN?"',
    sub="Cascading failure ate some push events; the fix is to push again.",
    customer="brenda",
    customer_line="My report never ran! I pushed the button. Nothing happened!",
    david_line="Brenda, the vendor's official fix is: push it again.",
    quote="Some events cannot be replayed. You can.",
    quote_by="Dr. Pat Reboot, Institute of Turning It Off and On Again",
    stamp_sub="PUSHED AGAIN",
    res="re-ran the workflow",
)

if __name__ == "__main__":
    import json
    manga_dir, char_dir, logo_path, out_png = sys.argv[1:5]
    entry = json.load(open(sys.argv[5], encoding="utf-8")) if len(sys.argv) > 5 else SAMPLE
    missing = [k for k in SAMPLE if k not in entry]
    if missing:
        sys.exit("entry.json missing keys: " + ", ".join(missing))
    sys.path.insert(0, manga_dir)
    import manga_factory as mf
    logo = Image.open(logo_path).convert("RGB")
    print(build(mf, entry, char_dir, logo, out_png))
