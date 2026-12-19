"""
Ticket Closed: the saveable loop end frame for every slot video (engagement item 3). Version 1.0 (12/19/2026).
Python 3.8+ with Pillow. Used by manga_factory.build_reel (8 PM Reel + noon meme video), news_to_video.py and
fix_to_video.py for content built in the new format (golive.is_new, see each builder).

What the end of a new-format video looks like: the video's OPENING frame art (the same picture as frame one) with ONE
action line added, held HOLD seconds, then the video ends, so playback loops straight back to frame one. No fade to
black and no separate outro card. Action line per slot:
  Fix        "Save this for the next ticket" + the command (large, readable) + "Fix #N"
  News       the one-line fact
  Meme/Reel  the closing question
Text stays inside SAFE (left 60, top 290, right 990, bottom 1250 of 1080x1920): clear of the TikTok / IG / FB
caption, button rail and top bar, the same margins fix_to_video.py uses for scene 2.

  hold = with_action(opening_frame, "How many icons are on your desktop right now?")
  hold = with_fix_action(opening_frame, "Fix #72", ["Get-ChildItem C:\\Users -Recurse -Filter \"*.xlsx\""])
"""
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
SAFE = (60, 290, 990, 1250)        # left, top, right, bottom
HOLD = 1.0                         # seconds the end frame is held (after a short crossfade into it)
NAVY = (0, 25, 74)
PANEL = (0, 18, 55)
ACCENT = (0, 94, 255)
GREEN = (3, 194, 82)
MUTED = (179, 189, 208)
CODE_BG = (30, 30, 30)
CODE_FG = (220, 220, 170)          # VS Code Dark+ functions colour, readable on the dark panel
_SANS = ["/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"]
_MONO = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", "DejaVuSansMono-Bold.ttf", "consolab.ttf",
         "courbd.ttf"]


def _font(names, size):
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _wrap(d, text, f, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _panel(img, box):
    """Rounded dark panel with the accent border, 92% opaque so the frame art still shows at the edges."""
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    od.rounded_rectangle(box, radius=28, fill=PANEL + (235,), outline=ACCENT + (255,), width=5)
    base = img.convert("RGBA")
    base.alpha_composite(over)
    return base.convert("RGB")


def with_action(frame, line, sizes=(64, 58, 52, 46, 40)):
    """Opening frame + one action line (the question or the fact), centred in the safe area."""
    img = frame.copy()
    d = ImageDraw.Draw(img)
    L, T, R, B = SAFE
    pad = 44
    for sz in sizes:
        f = _font(_SANS, sz)
        lines = _wrap(d, line, f, R - L - 2 * pad)
        lh = int(sz * 1.25)
        h = 2 * pad + lh * len(lines)
        if h <= (B - T) * 0.62:
            break
    top = (T + B) // 2 - h // 2
    img = _panel(img, [L, top, R, top + h])
    d = ImageDraw.Draw(img)
    y = top + pad
    for ln in lines:
        d.text((W / 2, y), ln, font=f, fill="white", anchor="ma")
        y += lh
    return img


def with_fix_action(frame, number, cmds, save="Save this for the next ticket"):
    """Opening frame + "Fix #N", the command(s) large in a Dark+ panel, and the save line."""
    img = frame.copy()
    d = ImageDraw.Draw(img)
    L, T, R, B = SAFE
    pad = 40
    cmds = [c for c in cmds if c.strip() and not c.lstrip().startswith("#")] or cmds
    inner = R - L - 2 * pad - 48
    sizes = (40, 36, 33, 30, 27, 25, 23)
    for csz in sizes:   # largest size where every command line fits unwrapped; wrap only at the smallest size
        cf = _font(_MONO, csz)
        fits = all(d.textlength(c, font=cf) <= inner for c in cmds)
        if not fits and csz != sizes[-1]:
            continue
        rows = []
        for c in cmds:
            if d.textlength(c, font=cf) <= inner:
                rows.append(c)
            else:
                parts = _wrap(d, c, cf, inner - d.textlength("  ", font=cf))
                rows += [parts[0]] + ["  " + x for x in parts[1:]]
        clh = int(csz * 1.45)
        code_h = 36 + clh * len(rows) + 24
        h = pad + 70 + 24 + code_h + 28 + 60 + pad
        if h <= B - T - 40:
            break
    top = max(T, (T + B) // 2 - h // 2)
    img = _panel(img, [L, top, R, top + h])
    d = ImageDraw.Draw(img)
    y = top + pad
    if number:
        nf = _font(_SANS, 52)
        nw = d.textlength(number.upper(), font=nf) + 48
        d.rounded_rectangle([W / 2 - nw / 2, y, W / 2 + nw / 2, y + 70], radius=16, fill=GREEN)
        d.text((W / 2, y + 35), number.upper(), font=nf, fill="white", anchor="mm")
    y += 70 + 24
    d.rounded_rectangle([L + pad, y, R - pad, y + code_h], radius=16, fill=CODE_BG)
    cy = y + 36 - 6
    for r in rows:
        d.text((L + pad + 24, cy), r, font=cf, fill=CODE_FG)
        cy += clh
    y += code_h + 28
    sf = _font(_SANS, 46)
    d.text((W / 2, y), save, font=sf, fill=GREEN, anchor="ma")
    return img


def inside_safe(box):
    L, T, R, B = SAFE
    return box[0] >= L and box[1] >= T and box[2] <= R and box[3] <= B
