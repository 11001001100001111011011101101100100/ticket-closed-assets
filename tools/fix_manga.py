"""
Ticket Closed: Fix of the Day, manga look (approved by David 2026-12-04). 1080x1350 JPG. Pillow only.
One big "DAVID'S FIX" panel (problem as a manga shout, sub line, David + speech bubble with the fix,
navy halftone + speed lines; no user panel), admin + shell/PowerShell-version badges, VS Code Dark+ code panel,
HEADS UP burst, why it works, green TICKET CLOSED stamp + "Ticket closed. (Resolution: ...)", footer.
Reuses helpers from manga_factory.py and the highlighter from fix_card.py; content from fix_data.py + fix_data_new.py.

12/19/2026: new-format fixes (golive.is_new("fix", date), 2027-02-01 on) get a "FIX #N" badge at the right of the red
tag row (number from fix_numbers.py). Older cards are unchanged.

Run: python fix_manga.py <repo_root> <char_dir> [YYYY-MM-DD ...]
  writes <repo>/<year>/<MM-Month>/daily-fix/<date>_fix.jpg. Captions (.txt) are not touched.
"""
import calendar, datetime, math, os, sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import manga_factory as mf
import fix_card as fc
from fix_data import shown_number

W, H = 1080, 1350
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
STRIP = (1166, 1262)
# Cmdlets that exist only in Windows PowerShell 5.1 (removed in PowerShell 7).
PS51_ONLY = ("Get-WmiObject", "Checkpoint-Computer", "Get-EventLog", "Clear-EventLog", "Test-ComputerSecureChannel",
             "Reset-ComputerMachinePassword", "Get-ComputerRestorePoint", "Restore-Computer", "Invoke-WmiMethod",
             "Set-WmiInstance", "New-WebServiceProxy", "Add-Computer", "Remove-Computer")


def admin_badge(e):
    s = e["sub"].lower()
    if "no admin" in s:
        return "NO ADMIN NEEDED", mf.GREEN
    if "admin recommended" in s:
        return "ADMIN RECOMMENDED", mf.ORANGE
    if "admin" in s or "Administrator" in e["runin"]:
        return "NEEDS ADMIN", mf.RED
    return "NO ADMIN NEEDED", mf.GREEN


def shell_badge(e):
    r = e["runin"]
    if r.startswith("Open PowerShell"):
        code = " ".join(e["code"]).lower()
        if any(c.lower() in code for c in PS51_ONLY) or ("5.1" in e["sub"] and "7" not in e["sub"]):
            return "WINDOWS POWERSHELL 5.1 ONLY"
        return "POWERSHELL 5.1 + 7+"
    if r.startswith("Open Command Prompt"):
        return "COMMAND PROMPT"
    if "Win+R" in r:
        return "RUN BOX (WIN+R)"
    return r.replace(" and run:", "").upper()[:30]


def panel_fix(e, dav, poly):
    top, bot_l, bot_r = poly[0][1], poly[3][1], poly[2][1]
    im = mf.screentone((W, H), step=12, r=2.0, color=(20, 52, 120), bg=mf.NAVY)
    mf.speed_lines(im, (int(W * 0.78), int((top + bot_l) / 2)), count=130, color=(0, 12, 40), inner=200, seed=11)
    dh = min(500, bot_r - top - 30)
    dv = dav.resize((int(dav.width * dh / dav.height), dh), Image.LANCZOS)
    dx = W - 30 - dv.width + 20
    im.paste(dv, (dx, bot_r - dh), dv)
    d = ImageDraw.Draw(im)
    pf = mf.F(48, italic=True)
    from fix_data import title
    lines = mf.wrap(d, title(e), pf, int(W * 0.58))
    yy = top + 76
    for ln in lines:
        d.text((52, yy), ln, font=pf, fill="white", stroke_width=6, stroke_fill=mf.INK); yy += pf.size + 8
    sf = mf.F(23, False)
    for ln in mf.wrap(d, e["sub"], sf, int(W * 0.58))[:2]:
        d.text((54, yy + 4), ln, font=sf, fill=(217, 231, 255), stroke_width=3, stroke_fill=mf.INK); yy += 30
    mouth = (dx + int(dv.width * 0.40), bot_r - dh + int(dh * 0.47))
    mf.speech_bubble(d, (44, yy + 18, int(W * 0.60), bot_l - 26), mouth, e["david"], 36)
    return im


def badge(d, x, y, text, font, fill):
    tw = d.textlength(text, font=font)
    d.rounded_rectangle([x, y, x + tw + 32, y + font.size + 18], 10, fill=fill, outline="white", width=3)
    d.text((x + 16, y + 9), text, font=font, fill="white")
    return x + tw + 32 + 12


def burst(d, c, rx, ry, n=14):
    pts = [(c[0] + math.cos(i / (n * 2) * 2 * math.pi) * rx * (1.0 if i % 2 == 0 else 0.72),
            c[1] + math.sin(i / (n * 2) * 2 * math.pi) * ry * (1.0 if i % 2 == 0 else 0.72)) for i in range(n * 2)]
    d.polygon(pts, fill=mf.ORANGE)
    d.line(pts + [pts[0]], fill=mf.INK, width=4)


def build(e, char_dir, logo, out_jpg):
    img = Image.new("RGB", (W, H), mf.NAVY)
    d = ImageDraw.Draw(img)
    # ---- measure the lower blocks first; the panel takes what is left
    code = e["code"]
    msz = 27
    while msz > 18 and max(ImageFont.truetype(MONO, msz).getlength(l) for l in code) > W - 120:
        msz -= 1
    mfont = ImageFont.truetype(MONO, msz)
    lh = int(msz * 1.6)
    code_h = 40 + lh * len(code) + 10
    wf = mf.F(26, False)
    wl = mf.wrap(d, e["warn"], wf, W - 290)[:3]
    wh = max(72, 24 + 34 * len(wl))
    rf, lf = mf.F(25, False), mf.F(25)
    lead = "Why it works: "
    why = mf.wrap(d, lead + e["why"], rf, W - 70)[:2]
    why_h = 32 * len(why)
    lower = 44 + 14 + code_h + 20 + wh + 12 + why_h
    panel_bot = min(728, STRIP[0] - 12 - lower - 14)
    poly = [(30, 166), (1050, 166), (1050, panel_bot - 28), (30, panel_bot)]
    # ---- header + red tag
    f1 = mf.F(46)
    d.text((40, 26), "TICKET CLOSED:", font=f1, fill="white")
    d.text((40 + d.textlength("TICKET CLOSED:", font=f1) + 14, 26), "FIX OF THE DAY", font=f1, fill=mf.GREEN)
    tf = mf.F(26)
    tag = "TODAY'S FIX: " + e["res"].upper()
    while d.textlength(tag, font=tf) > W - 90 and tf.size > 18:
        tf = mf.F(tf.size - 1)
    num = shown_number(e)
    if num:   # 12/19/2026: keep the tag clear of the FIX #N badge
        nf = mf.F(30)
        nw = d.textlength(num.upper(), font=nf) + 44
        while d.textlength(tag, font=tf) > W - 130 - nw and tf.size > 18:
            tf = mf.F(tf.size - 1)
    d.rectangle([0, 100, 40 + d.textlength(tag, font=tf) + 16, 100 + 26 + 28], fill=mf.RED)
    d.text((24, 114), tag, font=tf, fill="white")
    if num:
        d.rounded_rectangle([W - 30 - nw, 98, W - 30, 158], radius=12, fill=mf.GREEN, outline="white", width=3)
        d.text((W - 30 - nw / 2, 128), num.upper(), font=nf, fill="white", anchor="mm")
    # ---- panel
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    img.paste(panel_fix(e, mf.portrait("david", char_dir), poly), (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.line(poly + [poly[0]], fill="white", width=7, joint="curve")
    mf.caption_box(d, (50, 184), "DAVID'S FIX", mf.F(28), mf.GREEN)
    # ---- badges
    y = panel_bot + 14
    bf = mf.F(24)
    txt, col = admin_badge(e)
    x = badge(d, 30, y, txt, bf, col)
    badge(d, x, y, shell_badge(e), bf, mf.BLUE)
    # ---- code panel (VS Code Dark+), comic frame
    cy0 = y + 44 + 14
    cy1 = cy0 + code_h
    d.rectangle((36, cy0 + 8, W - 24, cy1 + 8), fill=mf.INK)
    d.rectangle((30, cy0, W - 30, cy1), fill=fc.C_BG, outline="white", width=5)
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        d.ellipse((52 + i * 22, cy0 + 14, 66 + i * 22, cy0 + 28), fill=c)
    d.text((W - 50, cy0 + 10), e["runin"].replace(" and run:", ""), font=mf.F(20, False), fill=(150, 150, 150), anchor="ra")
    yy = cy0 + 42
    for ln in code:
        xx = 54
        for t, c in fc.tokenize(ln):
            d.text((xx, yy), t, font=mfont, fill=c)
            xx += d.textlength(t, font=mfont)
        yy += lh
    # ---- HEADS UP
    wy = cy1 + 20
    d.rectangle((210, wy, W - 30, wy + wh), fill=(255, 241, 224), outline=mf.INK, width=4)
    burst(d, (120, wy + wh / 2), 104, 52)
    d.text((120, wy + wh / 2), "HEADS UP!", font=mf.F(26, italic=True), fill="white", stroke_width=3, stroke_fill=mf.INK, anchor="mm")
    ty = wy + (wh - 34 * len(wl)) / 2
    for ln in wl:
        d.text((240, ty), ln, font=wf, fill=(60, 40, 20)); ty += 34
    # ---- why it works
    yy = wy + wh + 12
    for i, ln in enumerate(why):
        if i == 0 and ln.startswith("Why it works:"):
            d.text((34, yy), lead, font=lf, fill=mf.GREEN)
            d.text((34 + d.textlength(lead, font=lf), yy), ln[len(lead):], font=rf, fill="white")
        else:
            d.text((34, yy), ln, font=rf, fill="white")
        yy += 32
    assert yy <= STRIP[0], (e["date"], yy)
    # ---- stamp + resolution strip
    y0, y1 = STRIP
    d.rectangle([0, y0, W, y1], fill=(0, 18, 55))
    st = mf.stamp("TICKET CLOSED", "FIXED", s=0.44, angle=-6)
    img.paste(st, (18, y0 + (y1 - y0 - st.height) // 2), st)
    d = ImageDraw.Draw(img)
    res = "Ticket closed. (Resolution: " + e["res"] + ".)"
    rfnt = mf.F(30)
    rl = mf.wrap(d, res, rfnt, W - st.width - 70)
    ry = (y0 + y1) / 2 - len(rl) * (rfnt.size + 8) / 2
    for ln in rl:
        d.text((st.width + 30, ry), ln, font=rfnt, fill="white"); ry += rfnt.size + 8
    # ---- footer
    fy = 1262
    ls = H - fy - 30
    img.paste(logo.resize((ls, ls), Image.LANCZOS), (40, fy + 15))
    d.text((40 + ls + 16, fy + (H - fy) / 2), "TICKET CLOSED: IT MEMES", font=mf.F(30), fill="white", anchor="lm")
    d.text((W - 40, fy + (H - fy) / 2), "Follow for daily IT fixes!", font=mf.F(24, False), fill=mf.MUTED, anchor="rm")
    os.makedirs(os.path.dirname(out_jpg), exist_ok=True)
    img.save(out_jpg, quality=92, optimize=True)
    return out_jpg


def fix_path(root, iso):
    dt = datetime.date.fromisoformat(iso)
    return os.path.join(root, str(dt.year), f"{dt.month:02d}-{calendar.month_name[dt.month]}", "daily-fix", f"{iso}_fix.jpg")


if __name__ == "__main__":
    from fix_data import FIXES
    from fix_data_new import FIXES_NEW
    root, char_dir = sys.argv[1], sys.argv[2]
    only = set(sys.argv[3:])
    logo = Image.open(os.path.join(char_dir, "ticket_closed_logo.png")).convert("RGB")
    for e in FIXES + FIXES_NEW:
        if only and e["date"] not in only:
            continue
        print(build(e, char_dir, logo, fix_path(root, e["date"])), shell_badge(e), admin_badge(e)[0], flush=True)
