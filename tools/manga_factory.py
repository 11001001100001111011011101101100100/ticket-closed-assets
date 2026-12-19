"""
Ticket Closed: manga-style "USER vs. IT" memes (12 PM, 1080x1350) and Reels (8 PM, 1080x1920, with sound).
Pillow + numpy + ffmpeg. Approved by David 2026-12-04.

Page: header "TICKET CLOSED: <NAME> vs. DAVID" + red topic tag, top panel "WHAT <NAME> SAYS" (customer + speech bubble),
bottom panel "WHAT DAVID HEARS" (David + cloud thought bubble), green TICKET CLOSED stamp, resolution line, footer.
Reel: panels wipe in one by one, stamp lands, then the question + follow end card. Sound from reel_audio.py
(original intro/outro sting + whooshes/ticks/thud, all synthesized, nothing licensed).
2026-12-13 (v1.1): character names in place of USER / IT (David's ask): header "BRENDA vs. DAVID", caption
"WHAT BRENDA SAYS". Name = entry "name" if given, else the customer key in capitals. build_reel(tag_when="TODAY'S")
turns a noon entry into a 1080x1920 video with the same timing and sound as the 8 PM Reel.
2026-12-19 (v1.2, engagement item 3): new-format videos (golive.is_new, 2027-02-01 on, or loop=True) end on the
opening frame (stage 0) with the closing question added (loop_frame.py), held 1 s, then stop so playback loops to
frame one. The separate question end card is gone for those. Older dates build exactly as before (loop=False).

Characters: <key>_character.png (white background) in char_dir: david, brenda, chad, gloria, pat, sam, tyler.
Data: manga_data.py (one entry per day = Reel; also the noon meme before 2026-12-10). Noon memes from 2026-12-10: noon_factory.py. Run: python manga_factory.py <repo_root> <char_dir> [YYYY-MM-DD ...]
"""
import math, os, random, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

NAVY, GREEN, BLUE, RED = (0, 25, 74), (3, 194, 82), (0, 94, 255), (214, 32, 39)
ORANGE, MUTED, INK = (255, 131, 49), (179, 189, 208), (12, 12, 16)
_FD = "/usr/share/fonts/truetype/liberation/"
HERE = os.path.dirname(os.path.abspath(__file__))


def F(sz, bold=True, italic=False):
    name = {(True, False): "Bold", (False, False): "Regular", (True, True): "BoldItalic", (False, True): "Italic"}[(bold, italic)]
    return ImageFont.truetype(_FD + "LiberationSans-" + name + ".ttf", max(10, int(sz)))


def wrap(d, text, font, maxw):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split():
            t = (cur + " " + w).strip()
            if d.textlength(t, font=font) <= maxw:
                cur = t
            else:
                lines.append(cur); cur = w
        lines.append(cur)
    return lines


# ---------------- characters ----------------
def cast_name(e):
    """Display name for the customer on a card: entry "name", else the character key in capitals (brenda -> BRENDA)."""
    return (e.get("name") or e["customer"]).upper()


def cut_white_bg(im, tol=14):
    """Near-white studio background -> transparent (flood fill from top and upper sides)."""
    im = im.convert("RGB")
    w, h = im.size
    mark = (255, 0, 255)
    seeds = [(x, 2) for x in range(2, w - 2, 48)]
    for y in range(2, int(h * 0.45), 48):
        seeds += [(2, y), (w - 3, y)]
    for sd in seeds:
        px = im.getpixel(sd)
        if min(px) >= 236 and px != mark:
            ImageDraw.floodfill(im, sd, mark, thresh=tol)
    r, g, b = im.split()
    m = ImageChops.darker(ImageChops.darker(r.point(lambda v: 255 if v == 255 else 0),
                                            g.point(lambda v: 255 if v == 0 else 0)),
                          b.point(lambda v: 255 if v == 255 else 0))
    alpha = ImageChops.invert(m).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.0))
    out = im.convert("RGBA")
    out.putalpha(alpha)
    return out


_PORTRAITS = {}


def portrait(key, char_dir):
    if key not in _PORTRAITS:
        for n in (key + "_character.png", key + "_character.PNG"):
            p = os.path.join(char_dir, n)
            if os.path.exists(p):
                cut = cut_white_bg(Image.open(p))
                _PORTRAITS[key] = cut.crop((0, 0, cut.width, int(cut.height * 0.76)))
                break
        else:
            raise FileNotFoundError(f"{key}_character.png not in {char_dir}")
    return _PORTRAITS[key]


# ---------------- manga drawing helpers ----------------
def screentone(size, step=14, r=2.2, color=(205, 210, 222), bg=(255, 255, 255)):
    im = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(im)
    for y in range(0, size[1], step):
        off = (step // 2) if (y // step) % 2 else 0
        for x in range(-step, size[0] + step, step):
            d.ellipse([x + off - r, y - r, x + off + r, y + r], fill=color)
    return im


def speed_lines(im, center, count=110, color=INK, inner=330, seed=4):
    rnd = random.Random(seed)
    d = ImageDraw.Draw(im)
    cx, cy = center
    R = math.hypot(*im.size) + 50
    for i in range(count):
        a = (i / count) * 2 * math.pi + rnd.uniform(-0.02, 0.02)
        r0 = inner + rnd.uniform(0, inner * 0.5)
        w = rnd.uniform(2, 7) / 1000 * 6
        d.polygon([(cx + math.cos(a - w) * R, cy + math.sin(a - w) * R),
                   (cx + math.cos(a + w) * R, cy + math.sin(a + w) * R),
                   (cx + math.cos(a) * r0, cy + math.sin(a) * r0)], fill=color)


def fit_text(d, text, box_w, box_h, start, min_sz=22, width_ratio=0.72, line_gap=10):
    sz = start
    while sz > min_sz:
        f = F(sz)
        lines = wrap(d, text, f, box_w * width_ratio)
        if len(lines) * (sz + line_gap) <= box_h * 0.70:
            return f, lines
        sz -= 2
    f = F(min_sz)
    return f, wrap(d, text, f, box_w * width_ratio)


def speech_bubble(d, box, tail_to, text, start_font):
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ang = math.atan2(tail_to[1] - cy, tail_to[0] - cx)
    bx, by = cx + math.cos(ang) * (x1 - x0) * 0.40, cy + math.sin(ang) * (y1 - y0) * 0.40
    perp = ang + math.pi / 2
    tw = (y1 - y0) * 0.10
    b1 = (bx + math.cos(perp) * tw, by + math.sin(perp) * tw)
    b2 = (bx - math.cos(perp) * tw, by - math.sin(perp) * tw)
    d.polygon([b1, tail_to, b2], fill=INK)
    d.ellipse([x0 - 7, y0 - 7, x1 + 7, y1 + 7], fill=INK)
    d.polygon([(b1[0] - math.cos(perp) * 7, b1[1] - math.sin(perp) * 7),
               (tail_to[0] - math.cos(ang) * 16, tail_to[1] - math.sin(ang) * 16),
               (b2[0] + math.cos(perp) * 7, b2[1] + math.sin(perp) * 7)], fill="white")
    d.ellipse([x0, y0, x1, y1], fill="white")
    f, lines = fit_text(d, text, x1 - x0, y1 - y0, start_font)
    lh = f.size + 10
    yy = cy - lh * len(lines) / 2
    for ln in lines:
        d.text((cx, yy), ln, font=f, fill=INK, anchor="ma"); yy += lh


def thought_bubble(d, box, trail_to, text, start_font, s=1.0):
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
    puffs = []
    for i in range(16):
        a = i / 16 * 2 * math.pi
        pr = (58 + (i % 3) * 10) * s
        puffs.append((cx + math.cos(a) * (rx - 30 * s), cy + math.sin(a) * (ry - 26 * s), pr))
    ang = math.atan2(trail_to[1] - cy, trail_to[0] - cx)
    ex, ey = cx + math.cos(ang) * (rx + 40 * s), cy + math.sin(ang) * (ry + 40 * s)
    dots = [(ex + (trail_to[0] - ex) * t, ey + (trail_to[1] - ey) * t, (26 - k * 7) * s) for k, t in enumerate((0.0, 0.45, 0.85))]
    for (px, py, pr) in puffs + dots:
        d.ellipse([px - pr - 6, py - pr - 6, px + pr + 6, py + pr + 6], fill=INK)
    d.ellipse([x0 + 24 * s, y0 + 20 * s, x1 - 24 * s, y1 - 20 * s], fill=INK)
    for (px, py, pr) in puffs + dots:
        d.ellipse([px - pr, py - pr, px + pr, py + pr], fill="white")
    d.ellipse([x0 + 30 * s, y0 + 26 * s, x1 - 30 * s, y1 - 26 * s], fill="white")
    f, lines = fit_text(d, text, x1 - x0, y1 - y0, start_font, width_ratio=0.78)
    lh = f.size + 10
    yy = cy - lh * len(lines) / 2
    for ln in lines:
        d.text((cx, yy), ln, font=f, fill=INK, anchor="ma"); yy += lh


def caption_box(d, xy, text, font, accent):
    x, y = xy
    tw = d.textlength(text, font=font)
    d.rectangle([x, y, x + tw + 36, y + font.size + 24], fill=INK, outline="white", width=3)
    d.rectangle([x, y, x + 10, y + font.size + 24], fill=accent)
    d.text((x + 22, y + 12), text, font=font, fill="white")


def sweat_drop(d, x, y, s=1.0):
    pts = [(x, y - 34 * s)] + [(x + math.cos(math.radians(i)) * 20 * s, y + math.sin(math.radians(i)) * 20 * s) for i in range(0, 181, 15)]
    d.polygon(pts, fill=(140, 200, 255), outline=INK)
    d.line([(x, y - 34 * s), (x + 20 * s, y)], fill=INK, width=4)
    d.line([(x, y - 34 * s), (x - 20 * s, y)], fill=INK, width=4)
    d.ellipse([x - 8 * s, y - 6 * s, x - 1 * s, y + 4 * s], fill="white")


def clock(d, c, r, hh, mm):
    x, y = c
    d.ellipse([x - r - 6, y - r - 6, x + r + 6, y + r + 6], fill=INK)
    d.ellipse([x - r, y - r, x + r, y + r], fill="white")
    for i in range(12):
        a = math.radians(i * 30 - 90)
        d.line([(x + math.cos(a) * r * 0.8, y + math.sin(a) * r * 0.8), (x + math.cos(a) * r * 0.93, y + math.sin(a) * r * 0.93)], fill=INK, width=5)
    am, ah = math.radians(mm * 6 - 90), math.radians((hh % 12 + mm / 60) * 30 - 90)
    d.line([(x, y), (x + math.cos(ah) * r * 0.5, y + math.sin(ah) * r * 0.5)], fill=INK, width=10)
    d.line([(x, y), (x + math.cos(am) * r * 0.8, y + math.sin(am) * r * 0.8)], fill=RED, width=6)
    d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=INK)


def stamp(text, sub, s=1.0, angle=-8):
    w, h = int(600 * s), int(180 * s)
    im = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([20, 20, w + 20, h + 20], int(22 * s), outline=GREEN, width=max(6, int(12 * s)))
    d.rounded_rectangle([20 + 16 * s, 20 + 16 * s, w + 20 - 16 * s, h + 20 - 16 * s], int(14 * s), outline=GREEN, width=4)
    d.text(((w + 40) / 2, 20 + 38 * s), text, font=F(60 * s), fill=GREEN, anchor="ma")
    d.text(((w + 40) / 2, 20 + 108 * s), sub, font=F(34 * s), fill=GREEN, anchor="ma")
    return im.rotate(angle, expand=True, resample=Image.BICUBIC)


# ---------------- layouts ----------------
# P1/P2 = panel polygons; s = scale for characters, fonts, bubbles. Everything else derives from these.
LAYOUTS = {
    "reel": dict(W=1080, H=1920, header=120, tag_y=128, s=1.0,
                 P1=[(36, 214), (1044, 214), (1044, 858), (36, 958)],
                 P2=[(36, 990), (1044, 890), (1044, 1600), (36, 1600)],
                 strip=(1622, 1790), footer=1790),
    "meme": dict(W=1080, H=1350, header=96, tag_y=100, s=0.70,
                 P1=[(30, 160), (1050, 160), (1050, 610), (30, 680)],
                 P2=[(30, 702), (1050, 632), (1050, 1130), (30, 1130)],
                 strip=(1146, 1262), footer=1262),
}


def poly_mask(L, poly):
    m = Image.new("L", (L["W"], L["H"]), 0)
    ImageDraw.Draw(m).polygon(poly, fill=255)
    return m


def panel_user(L, e, cust):
    W, H, s = L["W"], L["H"], L["s"]
    top, bot_lo = L["P1"][0][1], L["P1"][3][1]
    ph = bot_lo - top
    im = screentone((W, H))
    focus = (int(300 * s + 30), int(top + ph * 0.58))
    speed_lines(im, focus, count=90, color=(40, 44, 60), inner=int(300 * s), seed=hash(e["date"]) % 1000)
    d = ImageDraw.Draw(im)
    chh = int(560 * s)
    ch = cust.resize((int(cust.width * chh / cust.height), chh), Image.LANCZOS)
    im.paste(ch, (int(40 * s), bot_lo - chh + int(20 * s)), ch)
    d = ImageDraw.Draw(im)
    # corner: clock (time topics) and/or big SFX text
    if e.get("clock"):
        hh, mm = e["clock"]
        clock(d, (W - int(150 * s), top + int(102 * s)), int(66 * s), hh, mm)
        sfx_y = top + int(182 * s)
    else:
        sfx_y = top + int(60 * s)
    if e.get("sfx"):
        f = F(54 * s, italic=True)
        while d.textlength(e["sfx"], font=f) > W * 0.46 and f.size > 24:
            f = F(f.size - 2, italic=True)
        d.text((W - int(46 * s), sfx_y), e["sfx"], font=f, fill="white", stroke_width=max(4, int(6 * s)), stroke_fill=INK, anchor="ra")
    mouth = (int(40 * s) + int(ch.width * 0.62), bot_lo - chh + int(20 * s) + int(chh * 0.50))
    box = (int(W * 0.415), top + int(ph * 0.37), W - int(50 * s), top + int(ph * 0.80))
    speech_bubble(d, box, mouth, e["user"], 42 * s)
    return im


def panel_david(L, e, dav):
    W, H, s = L["W"], L["H"], L["s"]
    top_lo, bot = L["P2"][1][1], L["P2"][2][1]
    ph = bot - top_lo
    im = screentone((W, H), step=12, r=2.0, color=(20, 52, 120), bg=NAVY)
    speed_lines(im, (int(W * 0.74), int(top_lo + ph * 0.62)), count=120, color=(0, 12, 40), inner=int(280 * s), seed=11)
    d = ImageDraw.Draw(im)
    dh = int(600 * s)
    dv = dav.resize((int(dav.width * dh / dav.height), dh), Image.LANCZOS)
    dx = W - 36 - dv.width + int(30 * s)
    im.paste(dv, (dx, bot - dh), dv)
    d = ImageDraw.Draw(im)
    sweat_drop(d, dx + int(440 * s), bot - dh + int(150 * s), 1.2 * s)
    top_hi = L["P2"][0][1]
    box = (int(60 * s), top_hi + int(20 * s), int(W * 0.575), top_hi + int(20 * s) + int(ph * 0.52))
    thought_bubble(d, box, (dx + int(130 * s), bot - dh + int(150 * s)), e["thought"], 38 * s, s)
    return im


def render(L, e, stage, cust, dav, logo, tag_when=None):
    W, H, s = L["W"], L["H"], L["s"]
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    name = cast_name(e)
    vs = name + " vs. DAVID"
    f1 = F(56 if L["H"] > 1500 else 46)
    while d.textlength("TICKET CLOSED:", font=f1) + 14 + d.textlength(vs, font=f1) > W - 80 and f1.size > 30:
        f1 = F(f1.size - 2)
    hy = int((L["header"] - f1.size) / 2) + 4
    d.text((40, hy), "TICKET CLOSED:", font=f1, fill="white")
    d.text((40 + d.textlength("TICKET CLOSED:", font=f1) + 14, hy), vs, font=f1, fill=GREEN)
    tf = F(32 if L["H"] > 1500 else 26)
    when = tag_when or ("TONIGHT'S" if L["H"] > 1500 else "TODAY'S")
    tag = when + " TICKET: " + e["title"].upper()
    while d.textlength(tag, font=tf) > W - 90 and tf.size > 18:
        tf = F(tf.size - 1)
    d.rectangle([0, L["tag_y"], 40 + d.textlength(tag, font=tf) + 16, L["tag_y"] + tf.size + 28], fill=RED)
    d.text((24, L["tag_y"] + 14), tag, font=tf, fill="white")
    for poly, on, maker in ((L["P1"], stage >= 1, lambda: panel_user(L, e, cust)),
                            (L["P2"], stage >= 2, lambda: panel_david(L, e, dav))):
        if on:
            img.paste(maker(), (0, 0), poly_mask(L, poly))
        else:
            ImageDraw.Draw(img).polygon(poly, fill=(8, 34, 92))
        ImageDraw.Draw(img).line(poly + [poly[0]], fill="white", width=9 if s == 1 else 7, joint="curve")
    d = ImageDraw.Draw(img)
    cf = F(34 * max(s, 0.8))
    if stage >= 1:
        caption_box(d, (L["P1"][0][0] + 24, L["P1"][0][1] + 22), "WHAT " + name + " SAYS", cf, ORANGE)
    if stage >= 2:
        caption_box(d, (int(W * 0.555), L["P2"][1][1] + 22), "WHAT DAVID HEARS", cf, GREEN)
    y0, y1 = L["strip"]
    d.rectangle([0, y0, W, y1], fill=(0, 18, 55))
    if stage >= 3:
        st = stamp("TICKET CLOSED", e.get("stamp", "RESOLVED"), s=max(s, 0.75))
        img.paste(st, (int(40 * s), L["P2"][2][1] - st.height + int(10 * s)), st)
        d = ImageDraw.Draw(img)
        rf = F(36 * max(s, 0.8))
        rl = wrap(d, "Ticket closed. " + e["res"], rf, W - 120)
        yy = (y0 + y1) / 2 - len(rl) * (rf.size + 10) / 2
        for ln in rl:
            d.text((W / 2, yy), ln, font=rf, fill="white", anchor="ma"); yy += rf.size + 10
    fy = L["footer"]
    d.rectangle([0, fy, W, H], fill=NAVY)
    ls = H - fy - 34
    img.paste(logo.resize((ls, ls), Image.LANCZOS), (40, fy + 17))
    ff = F(36 if H > 1500 else 30)
    d.text((40 + ls + 16, fy + (H - fy) / 2), "TICKET CLOSED: IT MEMES", font=ff, fill="white", anchor="lm")
    d.text((W - 40, fy + (H - fy) / 2), "Follow for daily IT memes!", font=F(28 if H > 1500 else 24, False), fill=MUTED, anchor="rm")
    return img


def end_card(e, logo, W=1080, H=1920):
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    img.paste(logo.resize((560, 560), Image.LANCZOS), ((W - 560) // 2, 360))
    yy = 1010
    for ln in wrap(d, e["q"], F(62), W - 140):
        d.text((W / 2, yy), ln, font=F(62), fill="white", anchor="ma"); yy += 76
    d.text((W / 2, yy + 20), "Tell us in the comments", font=F(36, False), fill=MUTED, anchor="ma")
    d.rounded_rectangle([210, 1420, 870, 1520], 50, fill=BLUE)
    d.text((W / 2, 1470), "FOLLOW FOR DAILY IT MEMES", font=F(36), fill="white", anchor="mm")
    d.text((W / 2, 1800), "TICKET CLOSED: IT MEMES", font=F(30), fill=MUTED, anchor="ma")
    return img


DURS = [1.6, 2.3, 2.6, 1.8, 2.4]   # intro, user panel, David panel, stamp, end card (0.35 s fades) -> 11.05 s
FADE = 0.35


def build_meme(e, out_png, out_jpg, char_dir, logo):
    img = render(LAYOUTS["meme"], e, 3, portrait(e["customer"], char_dir), portrait("david", char_dir), logo)
    img.save(out_png, optimize=True)
    img.save(out_jpg, quality=92, optimize=True)


def build_reel(e, out_mp4, char_dir, logo, tag_when=None, loop=None):
    import reel_audio as ra
    if loop is None:   # v1.2: new-format dates end on the opening frame + question (loop_frame.py)
        from golive import is_new
        loop = bool(e.get("date")) and is_new("meme" if tag_when == "TODAY'S" else "reel", e["date"])
    L = LAYOUTS["reel"]
    tmp = tempfile.mkdtemp(prefix="manga_")
    try:
        cust, dav = portrait(e["customer"], char_dir), portrait("david", char_dir)
        frames = []
        for st in range(4):
            p = os.path.join(tmp, f"s{st}.png"); render(L, e, st, cust, dav, logo, tag_when).save(p); frames.append(p)
        p = os.path.join(tmp, "s4.png")
        if loop:
            import loop_frame as lf
            lf.with_action(Image.open(frames[0]).convert("RGB"), e["q"]).save(p)
            DURS_ = DURS[:4] + [lf.HOLD]   # 1 s hold replaces the 2.4 s end card
        else:
            end_card(e, logo).save(p)
            DURS_ = DURS
        frames.append(p)
        total = sum(DURS_) + FADE
        t1, t2, t3, t4 = DURS_[0], sum(DURS_[:2]), sum(DURS_[:3]), sum(DURS_[:4])
        wav = os.path.join(tmp, "a.wav")
        end_at = t4
        if loop:   # the whole outro sting ends on the last frame (the 1 s hold is shorter than the sting)
            end_at = max(t3 + 0.3, total - len(ra.outro_sting()) / ra.SR - 0.05)
        ra.save(wav, ra.reel_mix(total, panel_times=(t1, t2), stamp_at=t3 - 0.1, end_at=end_at,
                                 tick_span=(t1 + 0.3, t2 - 0.1) if e.get("clock") else None))
        args = ["ffmpeg", "-v", "error", "-y"]
        for f, t in zip(frames, DURS_):
            args += ["-loop", "1", "-framerate", "30", "-t", str(t + FADE), "-i", f]
        args += ["-i", wav]
        chain, last, off = [], "[0:v]", 0.0
        for i in range(1, len(frames)):
            off += DURS_[i - 1]
            chain.append(f"{last}[{i}:v]xfade=transition={'wipedown' if i in (1, 2) else 'fade'}:duration={FADE}:offset={off:.2f}[v{i}]")
            last = f"[v{i}]"
        args += ["-filter_complex", ";".join(chain) + f";{last}format=yuv420p[out]", "-map", "[out]", "-map", f"{len(frames)}:a",
                 "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-c:a", "aac", "-b:a", "160k",
                 "-shortest", "-movflags", "+faststart", out_mp4]
        subprocess.run(args, check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def month_dir(root, iso):
    import datetime
    d = datetime.date.fromisoformat(iso)
    return os.path.join(root, str(d.year), d.strftime("%m-%B"))


def build_day(e, root, char_dir, logo, reel=True, meme=True):
    md = month_dir(root, e["date"])
    iso = e["date"]
    if meme:
            build_meme(e, os.path.join(md, "daily-meme", f"{iso}_meme.png"), os.path.join(md, "daily-meme", f"{iso}_meme.jpg"), char_dir, logo)
    if reel:
        build_reel(e, os.path.join(md, "daily-reel", f"{iso}_reel.mp4"), char_dir, logo)


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    from manga_data import ENTRIES
    from noon_data import NOON  # since 2026-12-10 the noon meme comes from noon_factory.py; never overwrite it here
    noon_dates = {n["date"] for n in NOON}
    root, char_dir = sys.argv[1], sys.argv[2]
    only = set(sys.argv[3:])
    logo = Image.open(os.path.join(char_dir, "ticket_closed_logo.png")).convert("RGB")
    for e in ENTRIES:
        if only and e["date"] not in only:
            continue
        build_day(e, root, char_dir, logo, meme=e["date"] not in noon_dates)
        print("built", e["date"], flush=True)
