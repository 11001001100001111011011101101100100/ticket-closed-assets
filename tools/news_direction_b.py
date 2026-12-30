"""
Ticket Closed: Daily News in the BOLD look ("Direction B", reference tools/daily-news-card-format-b.webp), v2 cast.
Owner-approved 2026-12-30. Used by news_manga.py and news_to_video.py for entry dates 2027-01-01 and later;
older dates keep the manga look. Python 3 + Pillow only.

Everything it needs is in this repo: fonts in tools/fonts/ (Inter Display, SIL OFL, see LICENSE-Inter.txt) and the
approved v2 character sheets in characters/. The old <key>_character.png files in the job's working folder are NOT used
(that chad is the retired manager; the news Chad is Chad Shaver, shown as "Chad").

card(e, stage)             1080x1350 card (png/jpg)
card(e, stage, tall=True)  1080x1920 video frame. stage 0 headline, 1 + customer, 2 + David, 3 = full
fact_frame(frame0, fact)   loop end frame: opening frame + the one-line fact
Every text auto-fits (shrinks and wraps); nothing is cut off.
"""
import math, os, random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

FIRST_DAY = "2027-01-01"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GREEN, GREEN_HI, ORANGE, RED = (95, 225, 40), (170, 255, 90), (255, 140, 30), (214, 22, 32)
INK, WHITE, SUB, MUTED = (10, 14, 30), (255, 255, 255), (150, 192, 255), (170, 182, 210)
HEAVY, SEMI, BOLD = "InterDisplay-BlackItalic", "InterDisplay-SemiBoldItalic", "InterDisplay-Bold"


def active(e):
    """True when this entry gets the bold look. Uses entry "date"; without one, the dateline month (old look = DEC)."""
    date = str(e.get("date") or "")
    if date:
        return date >= FIRST_DAY
    month = str(e.get("dateline", "")).strip().upper()[:3]
    return month in ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV")


# ---------------- v2 cast cutouts ----------------
SHEET = {
    "david": "david-dimensional-sheet-v2", "brenda": "brenda-reference-sheet-v2", "gloria": "gloria-reference-sheet-v2",
    "tyler": "tyler-reference-sheet-v2", "sam": "sam-reference-sheet-v2", "chad": "chad-shaver-reference-sheet-v2",
}
# (character, mood) -> crop box on the sheet. David always keeps the mug and the deadpan.
CROP = {
    ("david", "calm"): (20, 110, 712, 862),
    ("brenda", "calm"): (150, 20, 830, 648), ("brenda", "alarm"): (940, 20, 1660, 648),
    ("gloria", "calm"): (140, 10, 800, 648), ("gloria", "alarm"): (945, 20, 1660, 648),
    ("tyler", "calm"): (30, 0, 920, 655), ("tyler", "alarm"): (968, 0, 1702, 655),
    ("sam", "calm"): (160, 0, 778, 668), ("sam", "alarm"): (998, 0, 1760, 668),
    ("chad", "calm"): (970, 300, 1398, 1095), ("chad", "alarm"): (410, 300, 985, 1095),
}
# neighbouring poses that reach into a crop box (sheet coordinates), painted out before the cut
ERASE = {("chad", "alarm"): [(0, 650, 500, 1344), (965, 700, 1010, 1344)], ("chad", "calm"): [(0, 0, 986, 660)]}
_CUTS = {}


def cut(who, mood="calm"):
    """Transparent pose cut from the approved sheet (flood fill of the plain sheet background)."""
    if (who, mood) not in CROP:
        mood = "calm"
    if (who, mood) not in _CUTS:
        sheet = Image.open(os.path.join(ROOT, "characters", SHEET[who] + ".webp")).convert("RGB")
        for box in ERASE.get((who, mood), []):
            ImageDraw.Draw(sheet).rectangle(box, fill=sheet.getpixel((2, 2)))
        src = sheet.crop(CROP[(who, mood)])
        work = src.copy()
        w, h = work.size
        bg, mark = work.getpixel((2, 2)), (255, 0, 255)
        seeds = [(x, 1) for x in range(1, w - 1, 10)] + [(x, y) for y in range(1, int(h * 0.93), 10) for x in (1, w - 2)]
        for s in seeds:
            p = work.getpixel(s)
            if p != mark and sum(abs(a - b) for a, b in zip(p, bg)) <= 18:
                ImageDraw.floodfill(work, s, mark, thresh=20)
        r, g, b = work.split()
        m = ImageChops.darker(ImageChops.darker(r.point(lambda v: 255 if v == 255 else 0),
                                                g.point(lambda v: 255 if v == 0 else 0)),
                              b.point(lambda v: 255 if v == 255 else 0))
        out = src.convert("RGBA")
        out.putalpha(ImageChops.invert(m).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8)))
        box = out.getbbox()
        _CUTS[(who, mood)] = out.crop((box[0], box[1], box[2], h))
    return _CUTS[(who, mood)]


# ---------------- text ----------------
_FONTS = {}


def F(size, name=HEAVY):
    k = (int(size), name)
    if k not in _FONTS:
        _FONTS[k] = ImageFont.truetype(os.path.join(HERE, "fonts", name + ".otf"), int(size))
    return _FONTS[k]


def width(s, size, name=HEAVY, sx=0.84, stroke=0):
    return F(size, name).getlength(s) * sx + stroke * 2


def sprite(s, size, fill, name=HEAVY, sx=0.84, stroke=0, sc=(2, 8, 32), shadow=0):
    """One line of condensed text as an RGBA sprite; the text starts at x=10."""
    f = F(size, name)
    a, d = f.getmetrics()
    w = int(f.getlength(s)) + 24 + stroke * 2 + shadow
    im = Image.new("RGBA", (w, a + d + stroke * 2 + shadow + 6), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    if shadow:
        dk = (0, 3, 20, 190)
        dr.text((10 + shadow, stroke + shadow), s, font=f, fill=dk, stroke_width=stroke, stroke_fill=dk)
    dr.text((10, stroke), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=sc)
    return im.resize((max(1, int(w * sx)), im.height), Image.LANCZOS)


def put(img, sp, x, y):
    img.paste(sp, (int(x), int(y)), sp)


def text(img, x, y, s, size, fill, name=HEAVY, sx=0.84, stroke=0, shadow=0, anchor="l"):
    w = width(s, size, name, sx)
    left = x - 10 * sx - (w / 2 if anchor == "m" else w if anchor == "r" else 0)
    put(img, sprite(s, size, fill, name, sx, stroke, shadow=shadow), left, y)


def wrap(s, size, maxw, name=HEAVY, sx=0.84):
    lines, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if width(t, size, name, sx) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit(s, maxw, maxh, start, low, name=HEAVY, sx=0.84, gap=1.14, max_lines=9):
    """Largest size from start down to low that fits; past low it keeps shrinking until no word sticks out."""
    size = start
    while True:
        lines = wrap(s, size, maxw, name, sx)
        wide_ok = all(width(l, size, name, sx) <= maxw for l in lines)
        if wide_ok and len(lines) <= max_lines and len(lines) * size * gap <= maxh:
            return size, lines
        if (size <= low and wide_ok) or size <= 12:
            return size, lines
        size -= 2


def headline(img, x, y, s, maxw, maxh, start, low=34, center=False):
    """Big white italic headline, the last words (payoff) in green. Returns the bottom y."""
    size, lines = fit(s, maxw, maxh, start, low, max_lines=3, gap=1.08)
    total = len(s.split())
    green_from = total - (2 if total >= 4 else 1)
    n, lh = 0, int(size * 1.08)
    for ln in lines:
        words = ln.split()
        k = max(0, min(len(words), green_from - n))
        parts = [(p, c) for p, c in ((" ".join(words[:k]), WHITE), (" ".join(words[k:]), GREEN)) if p]
        space = width(" ", size)
        w = sum(width(p, size) for p, _ in parts) + space * (len(parts) - 1)
        cx = x + (maxw - w) / 2 if center else x
        for p, c in parts:
            text(img, cx, y, p, size, c, stroke=3, shadow=4)
            cx += width(p, size) + space
        n += len(words)
        y += lh
    return y + int(size * 0.14)


# ---------------- background, masthead, banner ----------------
_BG = {}


def background(W, H):
    if (W, H) not in _BG:
        col = Image.new("RGB", (1, H))
        stops = [(0.0, (8, 36, 104)), (0.3, (4, 22, 70)), (0.75, (3, 18, 58)), (1.0, (2, 12, 40))]
        for y in range(H):
            t = y / (H - 1)
            for (a, ca), (b, cb) in zip(stops, stops[1:]):
                if a <= t <= b:
                    k = (t - a) / (b - a)
                    col.putpixel((0, y), tuple(int(ca[i] + (cb[i] - ca[i]) * k) for i in range(3)))
                    break
        img = col.resize((W, H))
        rays = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(rays)
        rnd = random.Random(5)
        for _ in range(34):                       # diagonal light streaks, strongest top left
            x, y = rnd.uniform(-400, W * 0.75), rnd.uniform(0, H * 0.34)
            ln = rnd.uniform(220, 620)
            d.line([(x, y + ln * 0.42), (x + ln, y)], fill=int(rnd.uniform(35, 120)), width=int(rnd.uniform(3, 22)))
        rays = rays.filter(ImageFilter.GaussianBlur(7))
        _BG[(W, H)] = Image.composite(Image.new("RGB", (W, H), (60, 140, 255)), img, rays.point(lambda v: v * 0.7))
    return _BG[(W, H)].copy()


def brush(img, x0, x1, y, thick=16):
    rnd = random.Random(21)
    for off, th, c in ((0, thick, GREEN), (thick * 0.9, thick * 0.38, (70, 190, 30))):
        a, b, n = x0 + off * 2.4, x1 - off * 3.0, 24
        top = [(a + (b - a) * i / n, y + off - (i / n) * 14 + rnd.uniform(-2, 2)) for i in range(n + 1)]
        bot = [(px, py + th * (0.25 + 0.75 * math.sin(math.pi * min(0.95, max(0.08, i / n)))))
               for i, (px, py) in enumerate(top)]
        ImageDraw.Draw(img).polygon(top + bot[::-1], fill=c)


def masthead(img, y, s1, s2, line2="DAILY NEWS"):
    """'TICKET CLOSED:' white over a bigger green second line, with the brush underline."""
    W = img.width
    layer = Image.new("RGBA", (W + 80, int(s1 * 1.1 + s2 * 1.45) + 60), (0, 0, 0, 0))
    text(layer, (W + 80) / 2, 12, "TICKET CLOSED:", s1, WHITE, stroke=2, shadow=7, anchor="m")
    y2 = 12 + int(s1 * 0.98)
    sp = sprite(line2, s2, GREEN, stroke=3, sc=(8, 45, 12), shadow=8)
    grad = Image.new("RGB", (1, sp.height))
    for i in range(sp.height):
        t = min(1, max(0, (i / sp.height - .2) * 2))
        grad.putpixel((0, i), tuple(int(GREEN_HI[k] + (GREEN[k] - GREEN_HI[k]) * t) for k in range(3)))
    face = sprite(line2, s2, WHITE)
    g = grad.resize(face.size).convert("RGBA")
    g.putalpha(face.split()[3])
    x = (W + 80 - width(line2, s2)) / 2 - 10 * 0.84
    put(layer, sp, x, y2)
    put(layer, g, x, y2 + 3)
    bottom = y2 + int(s2 * 1.14)
    w2 = max(width(line2, s2), width("TICKET CLOSED:", s1))
    brush(layer, (W + 80 - w2) / 2 - 10, (W + 80 + w2) / 2 + 20, bottom, max(10, int(s2 * 0.12)))
    put(img, layer.rotate(1.6, resample=Image.BICUBIC, expand=False), -40, y)


def banner(img, label, y, size):
    """Slanted red banner, white italic text, centred. Returns bottom y."""
    w = width(label, size) + 90
    x0, h = (img.width - w) / 2, int(size * 1.62)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    poly = [(x0 + 26, y), (x0 + w + 26, y - 4), (x0 + w - 26, y + h), (x0 - 26, y + h + 4)]
    d.polygon([(a + 6, b + 8) for a, b in poly], fill=(0, 4, 26, 170))
    d.polygon(poly, fill=RED + (255,))
    d.line([poly[0], poly[1]], fill=(255, 100, 100, 255), width=3)
    img.paste(layer, (0, 0), layer)
    text(img, img.width / 2, y + (h - size * 1.22) / 2, label, size, WHITE, anchor="m")
    return y + h + 4


# ---------------- panels, tags, bubbles ----------------
def scene(w, h, white, seed):
    S = 2
    rnd = random.Random(seed)
    im = Image.new("RGB", (w * S, h * S), WHITE if white else (8, 42, 130))
    d = ImageDraw.Draw(im)
    step = 26
    for j, y in enumerate(range(0, h * S, step)):
        for x in range(0, w * S, step):
            x2 = x + (step // 2 if j % 2 else 0)
            d.ellipse([x2 - 4, y - 4, x2 + 4, y + 4], fill=(200, 208, 224) if white else (30, 75, 170))
    cx, cy, R, n = w * S / 2, h * S * 0.62, w * S + h * S, 110
    for i in range(n):
        a = i / n * math.tau + rnd.uniform(-.02, .02)
        r0 = min(w, h) * S * 0.56 * (1 + rnd.random() * .5)
        wd = rnd.uniform(.006, .02)
        d.polygon([(cx + math.cos(a - wd) * R, cy + math.sin(a - wd) * R),
                   (cx + math.cos(a + wd) * R, cy + math.sin(a + wd) * R),
                   (cx + math.cos(a) * r0, cy + math.sin(a) * r0)], fill=(45, 52, 80) if white else (2, 14, 55))
    im = im.resize((w, h), Image.LANCZOS)
    if not white:
        hl = Image.new("L", (w, h), 0)
        ImageDraw.Draw(hl).ellipse([w * .2, h * .12, w * .95, h * 1.15], fill=170)
        im = Image.composite(Image.new("RGB", (w, h), (60, 135, 255)), im,
                             hl.filter(ImageFilter.GaussianBlur(max(20, w // 10))))
    return im


def glow_box(img, box, color, r=26, line=5):
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle(box, r, outline=color + (255,), width=line + 9)
    g = g.filter(ImageFilter.GaussianBlur(9))
    img.paste(g, (0, 0), g)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, r, outline=color, width=line)
    inner = (225, 255, 220) if color == GREEN else (255, 232, 205)
    d.rounded_rectangle([box[0] + 2, box[1] + 2, box[2] - 2, box[3] - 2], r - 2, outline=inner, width=2)


def panel(img, box, white, who=None, mood="calm", cx=0.5, char_h=None, seed=7):
    """Rounded glowing panel; who=None draws the dim empty panel. Returns (left, top, w, h) of the character."""
    x0, y0, x1, y1 = [int(v) for v in box]
    w, h = x1 - x0, y1 - y0
    pos = None
    if not who:
        p = Image.new("RGB", (w, h), (7, 30, 88))
    else:
        p = scene(w, h, white, seed)
        c = cut(who, mood)
        ch = char_h or h - 14
        c = c.resize((max(1, int(c.width * ch / c.height)), ch), Image.LANCZOS)
        px = max(-int(c.width * 0.08), min(int(w * cx - c.width / 2), w - int(c.width * 0.92)))
        p.paste(c, (px, h - ch), c)
        pos = (x0 + px, y0 + h - ch, c.width, ch)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], 26, fill=255)
    img.paste(p, (x0, y0), m)
    glow_box(img, [x0, y0, x1, y1], (60, 110, 200) if not who else (ORANGE if white else GREEN))
    return pos


def name_tag(img, x, y, label, color, size):
    """Chunky slanted tag overlapping a panel's top-left corner."""
    w, h = int(width(label, size)) + 54, size + 24
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    poly = [(x + 18, y), (x + w + 18, y - 3), (x + w, y + h), (x, y + h + 3)]
    d.polygon([(a + 6, b + 8) for a, b in poly], fill=(0, 5, 30, 175))
    d.polygon(poly, fill=color + (255,))
    d.line(poly + [poly[0]], fill=(255, 255, 255, 255), width=3)
    img.paste(layer, (0, 0), layer)
    text(img, x + 9 + w / 2, y + (h - size * 1.22) / 2, label, size, (5, 22, 48) if color == GREEN else WHITE, anchor="m")


def bubble(img, box, tail, size, lines):
    """White speech bubble with semi-bold italic text (lines already fitted)."""
    S = 2
    x0, y0, x1, y1 = box
    layer = Image.new("RGBA", (img.width * S, img.height * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    B = [v * S for v in box]
    tx, ty = tail[0] * S, tail[1] * S
    cx, cy = (B[0] + B[2]) / 2, (B[1] + B[3]) / 2
    a = math.atan2(ty - cy, tx - cx)
    d.rounded_rectangle(B, min((B[3] - B[1]) * 0.46, 76 * S), fill=WHITE, outline=INK, width=4 * S)
    perp = a + math.pi / 2
    bx, by = cx + math.cos(a) * (B[2] - B[0]) * .36, cy + math.sin(a) * (B[3] - B[1]) * .34
    px, py = math.cos(perp) * 22 * S, math.sin(perp) * 22 * S
    d.polygon([(bx + px, by + py), (tx, ty), (bx - px, by - py)], fill=WHITE)
    for p in ((bx + px, by + py), (bx - px, by - py)):
        lo, hi = 0.0, 1.0                  # outline only the part of the tail outside the bubble
        for _ in range(20):
            mid = (lo + hi) / 2
            qx, qy = p[0] + (tx - p[0]) * mid, p[1] + (ty - p[1]) * mid
            inside = B[0] <= qx <= B[2] and B[1] <= qy <= B[3]
            lo, hi = (mid, hi) if inside else (lo, mid)
        d.line([(p[0] + (tx - p[0]) * hi, p[1] + (ty - p[1]) * hi), (tx, ty)], fill=INK, width=4 * S)
    put(img, layer.resize(img.size, Image.LANCZOS), 0, 0)
    lh = int(size * 1.2)
    y = (y0 + y1) / 2 - lh * len(lines) / 2 - size * 0.04
    for ln in lines:
        text(img, (x0 + x1) / 2, y, ln, size, (12, 16, 34), SEMI, 0.9, anchor="m")
        y += lh


def fit_bubble(s, w, max_h, start):
    size, lines = fit(s, w * 0.86, max_h - 36, start, 22, SEMI, 0.9, gap=1.2)
    return size, lines, max(96, len(lines) * int(size * 1.2) + 40)


def mood_for(line):
    return "alarm" if line.rstrip('"”').endswith("!") else "calm"


# ---------------- lower third ----------------
def expert(img, y, quote, by, size):
    """'EXPERT REACTION' tag, the quote beside it (wraps), the fake expert under the quote. Returns bottom y."""
    d = ImageDraw.Draw(img)
    tw = width("EXPERT REACTION", 26) + 40
    poly = [(46, y), (46 + tw, y), (28 + tw, y + 46), (28, y + 46)]
    d.polygon(poly, fill=(20, 85, 215))
    d.line(poly + [poly[0]], fill=(90, 160, 255), width=2)
    text(img, 56, y + 7, "EXPERT REACTION", 26, WHITE)
    x = 46 + tw + 18
    maxw = img.width - x - 30
    qs, lines = fit("“" + quote + "”", maxw, 2 * size * 1.2, size, 22, SEMI, 0.88, gap=1.2, max_lines=2)
    yy = y + 23 - qs * 0.62
    for ln in lines:
        text(img, x, yy, ln, qs, WHITE, SEMI, 0.88)
        yy += int(qs * 1.2)
    bs, bl = fit("— " + by, maxw, 2 * 26, 22, 18, SEMI, 0.9, gap=1.2, max_lines=2)
    yy += 4
    for ln in bl:
        text(img, x, yy, ln, bs, MUTED, SEMI, 0.9)
        yy += int(bs * 1.2)
    return yy


def stamp(img, x, cy, sub, angle=5):
    """Green TICKET CLOSED stamp, vertically centred on cy. Returns its right edge."""
    ssz = 24
    while width(sub, ssz) > 350 and ssz > 12:
        ssz -= 1
    sw = int(max(300, width(sub, ssz) + 40))
    st = Image.new("RGBA", (sw + 10, 96), (0, 0, 0, 0))
    ImageDraw.Draw(st).rounded_rectangle([3, 3, sw + 3, 89], 14, fill=(3, 24, 40, 238), outline=GREEN, width=6)
    text(st, (sw + 6) / 2, 6, "TICKET CLOSED", 36, GREEN, anchor="m")
    text(st, (sw + 6) / 2, 52, sub, ssz, GREEN, anchor="m")
    st = st.rotate(angle, expand=True, resample=Image.BICUBIC)
    put(img, st, x, cy - st.height / 2)
    return x + st.width


def resolution(img, x, cy, res, size):
    """'Ticket closed. (Resolution: ...)' beside the stamp, up to 3 lines."""
    maxw = img.width - x - 28
    rs, lines = fit("Ticket closed. (Resolution: " + res + ".)", maxw, 112, size, 20, SEMI, 0.9, gap=1.18, max_lines=3)
    y = cy - len(lines) * int(rs * 1.18) / 2 - rs * 0.04
    for ln in lines:
        text(img, x, y, ln, rs, WHITE, SEMI, 0.9)
        y += int(rs * 1.18)


def bottom_strip(img, h):
    """Green checkmark badge + 'TICKET CLOSED: DAILY NEWS', divider, the satire marking and the handle."""
    W, H = img.size
    y = H - h
    d = ImageDraw.Draw(img)
    d.rectangle([0, y, W, H], fill=(3, 16, 52))
    d.rectangle([0, y, W, y + 3], fill=(40, 100, 220))
    r = int(min(h * 0.33, 46))
    cx, cy = 34 + r, y + h // 2 + 2
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse([cx - r, cy - r, cx + r, cy + r], outline=GREEN + (255,), width=14)
    g = g.filter(ImageFilter.GaussianBlur(10))
    img.paste(g, (0, 0), g)
    d = ImageDraw.Draw(img)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(6, 40, 40), outline=GREEN, width=max(5, r // 7))
    d.line([(cx - r * .48, cy + r * .02), (cx - r * .12, cy + r * .38), (cx + r * .52, cy - r * .34)],
           fill=WHITE, width=max(8, r // 4), joint="curve")
    x = 34 + 2 * r + 24
    text(img, x, cy - 46, "TICKET CLOSED:", 37, WHITE)
    text(img, x, cy - 6, "DAILY NEWS", 41, GREEN)
    dx = x + max(width("TICKET CLOSED:", 37), width("DAILY NEWS", 41)) + 30
    d = ImageDraw.Draw(img)
    d.line([(dx, cy - 36), (dx, cy + 36)], fill=(70, 110, 190), width=2)
    size = 38
    while width("@ticketclosed_itmemes", size) > W - 30 - dx - 24 - width("Satire.", 30, SEMI, 0.9) - 18:
        size -= 2
    text(img, W - 30, cy - size * 0.62, "@ticketclosed_itmemes", size, GREEN, anchor="r")
    text(img, W - 50 - width("@ticketclosed_itmemes", size), cy - 19, "Satire.", 30, MUTED, SEMI, 0.9, anchor="r")


# ---------------- card (1080x1350) and video frame (1080x1920) ----------------
def card(e, stage=3, tall=False):
    """stage 0 = masthead + headline with empty panels, 1 = + customer, 2 = + David, 3 = + expert, stamp, resolution."""
    W, H = 1080, 1920 if tall else 1350
    who = e["customer"]
    name = (e.get("name") or who).upper()
    tag = "BREAKING NEWS // " + e["dateline"]
    img = background(W, H)
    if tall:
        masthead(img, 26, 108, 128)
        banner(img, tag, 362, 40)
        size, lines = fit(e["headline"], W - 92, 200, 88, 40, max_lines=3, gap=1.08)
        hh = len(lines) * int(size * 1.08) + int(size * 0.14)
        headline(img, 46, 444 + max(0, (200 - hh) // 2), e["headline"], W - 92, 200, 88, 40, center=True)
        ssz, sl = fit(e["sub"], W - 90, 72, 34, 22, SEMI, 0.9, gap=1.15, max_lines=2)
        y = 650
        for ln in sl:
            text(img, W / 2, y, ln, ssz, SUB, SEMI, 0.9, anchor="m")
            y += int(ssz * 1.15)
        p1, p2 = (30, 750, 1050, 1108), (30, 1152, 1050, 1490)
        if stage >= 1:
            pos = panel(img, p1, True, who, mood_for(e["customer_line"]), cx=0.22, seed=7)
            bs, bl, bh = fit_bubble(e["customer_line"], 540, p1[3] - p1[1] - 70, 50)
            top = p1[1] + (p1[3] - p1[1] - bh) // 2
            bubble(img, (480, top, 1024, top + bh), (pos[0] + pos[2] * 0.68, pos[1] + pos[3] * 0.56), bs, bl)
        else:
            panel(img, p1, True)
        name_tag(img, 16, p1[1] - 30, name, ORANGE, 44)
        if stage >= 2:
            pos = panel(img, p2, False, "david", cx=0.79, seed=11)
            bs, bl, bh = fit_bubble(e["david_line"], 540, p2[3] - p2[1] - 70, 50)
            top = p2[1] + (p2[3] - p2[1] - bh) // 2 + 14
            bubble(img, (56, top, 600, top + bh), (pos[0] + pos[2] * 0.22, pos[1] + pos[3] * 0.42), bs, bl)
        else:
            panel(img, p2, False)
        name_tag(img, 16, p2[1] - 30, "DAVID", GREEN, 44)
        if stage >= 3:
            expert(img, 1514, e["quote"], e["quote_by"], 38)
            right = stamp(img, 36, 1698, e["stamp_sub"])
            resolution(img, right + 20, 1698, e["res"], 36)
        bottom_strip(img, 150)
        return img

    masthead(img, 2, 76, 100)
    banner(img, tag, 232, 32)
    y = headline(img, 40, 298, e["headline"], W - 80, 144, 66, low=34)
    ssz, sl = fit(e["sub"], W - 84, 66, 29, 20, SEMI, 0.9, gap=1.15, max_lines=2)
    for ln in sl:
        text(img, 42, y, ln, ssz, SUB, SEMI, 0.9)
        y += int(ssz * 1.15)
    top, bottom = int(y) + 40, 962
    ph = bottom - top
    sides = (((28, top, 532, bottom), True, who, mood_for(e["customer_line"]), e["customer_line"], 7, 1),
             ((548, top, 1052, bottom), False, "david", "calm", e["david_line"], 11, 2))
    for box, white, char, mood, line, seed, at in sides:
        if stage >= at:
            bs, bl, bh = fit_bubble(line, 464, min(190, ph - 210), 34)
            ch = min(int((ph - 42 - bh) / 0.9), ph - 10)    # the bubble may cover a little hair, never the face
            pos = panel(img, box, white, char, mood, cx=0.5, char_h=ch, seed=seed)
            side = 0.68 if white else 0.32
            bubble(img, (box[0] + 20, top + 40, box[2] - 20, top + 40 + bh),
                   (pos[0] + pos[2] * side, max(top + 40 + bh + 22, pos[1] + pos[3] * 0.12)), bs, bl)
        else:
            panel(img, box, white)
    name_tag(img, 16, top - 30, name, ORANGE, 38)
    name_tag(img, 536, top - 30, "DAVID", GREEN, 38)
    if stage >= 3:
        expert(img, 986, e["quote"], e["quote_by"], 32)
        right = stamp(img, 34, 1160, e["stamp_sub"])
        resolution(img, right + 20, 1160, e["res"], 34)
    bottom_strip(img, 130)
    return img


def fact_frame(frame0, fact):
    """Loop end frame: the opening frame (headline + empty panels) with the one-line fact where the customer sits."""
    img = frame0.copy()
    box = [30, 750, 1050, 1108]
    ImageDraw.Draw(img).rounded_rectangle(box, 26, fill=(4, 20, 62))
    glow_box(img, box, GREEN)
    name_tag(img, box[0] - 12, box[1] - 30, "THE FACT", GREEN, 44)
    size, lines = fit(fact, 940, 270, 68, 32, max_lines=4)
    y = (box[1] + box[3]) / 2 - len(lines) * int(size * 1.14) / 2
    for ln in lines:
        text(img, 540, y, ln, size, WHITE, stroke=2, shadow=4, anchor="m")
        y += int(size * 1.14)
    return img
