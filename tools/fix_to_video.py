"""
Ticket Closed: turn a Fix of the Day card (1080x1350 JPG) into a vertical video for TikTok, Reels and Shorts.
Version 1.2 (12/19/2026; 1.1 12/12/2026). Python 3.8+ with Pillow, plus ffmpeg on PATH (both free). numpy only for the
sound.
1.2 (engagement item 3): with --loop (or automatically when the txt has a "FIX NUMBER:" line, which only new-format
     fixes get), the video ends on its opening frame (the card, no zoom) with "Fix #N", the command large and
     "Save this for the next ticket" added (loop_frame.py), held 1 s, then stops so playback loops to frame one.
     The total is --seconds + 1 s. --no-loop forces the 1.1 ending.
1.1: two scenes. Scene 1 shows the card nearly full width (3 s). Scene 2 redraws the commands large in a
     code panel so they read on a phone. 1.0 shrank the whole card to 720 px and the code was too small.

Output: 1080x1920, 9:16, H.264 + AAC, 30 fps, 12 s by default (3 to 90 s allowed, so it fits TikTok, an Instagram
Reel and a Facebook Reel). Scene 2 keeps text out of the top 290 px, the bottom 670 px and the right rail.
Scene 2 reads the commands from the card's .txt (same name as the .jpg): the lines after "Open ... and run:" in
the FACEBOOK CAPTION block, plus the "Heads up:" sentence. No .txt or no command block = scene 1 only.
Sound: the Ticket Closed intro and outro stings from reel_audio.py (original, synthesized, nothing to license).
If reel_audio.py or numpy is missing, the video gets a silent track instead.

  python fix_to_video.py <card.jpg> <out.mp4> [--seconds 12] [--txt card.txt] [--loop | --no-loop] [--fix-no N]

Read-only on the card and txt; writes only <out.mp4> (and a temp folder it deletes).
"""
import argparse, os, re, shutil, subprocess, sys, tempfile

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
SCENE1 = 3.0                   # seconds the full card shows before the commands
FADE = 0.4
BG = (0x00, 0x19, 0x4A)        # Chat theme BackgroundColor
ACCENT = (0x00, 0x5E, 0xFF)    # AccentColor
GREEN = (0x03, 0xC2, 0x52)     # SuccessColor / GradientEndColor
MUTED = (0xB3, 0xBD, 0xD0)     # MutedTextColor
WARN = (0xFF, 0x83, 0x31)      # WarningColor
CODE_BG = (0x1E, 0x1E, 0x1E)   # VS Code Dark+
CODE_FG = (0xD4, 0xD4, 0xD4)
CODE_FN = (0xDC, 0xDC, 0xAA)   # first word of a command (functions)
CODE_VAR = (0x9C, 0xDC, 0xFE)  # $variables
CODE_PARAM = (0x56, 0x9C, 0xD6)  # -Parameters, /switches
CODE_STR = (0xCE, 0x91, 0x78)  # "strings"
CODE_CMT = (0x6A, 0x99, 0x55)  # # comments
SAFE_TOP, SAFE_BOTTOM, LEFT, RIGHT = 290, H - 670, 60, W - 90


def font(size, kind="bold"):
    names = {"bold": ["Inter-Bold.otf", "Inter-Bold.ttf", "DejaVuSans-Bold.ttf", "segoeuib.ttf", "arialbd.ttf"],
             "regular": ["Inter-Regular.otf", "Inter-Regular.ttf", "DejaVuSans.ttf", "segoeui.ttf", "arial.ttf"],
             "mono": ["CascadiaMono.ttf", "consola.ttf", "DejaVuSansMono.ttf", "cour.ttf"],
             "monobold": ["CascadiaMono.ttf", "consolab.ttf", "DejaVuSansMono-Bold.ttf", "courbd.ttf"]}[kind]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default()


def base_frame():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for x in range(W):                                   # blue-to-green bars, top and bottom (Chat gradient)
        t = x / (W - 1)
        c = tuple(int(ACCENT[i] + (GREEN[i] - ACCENT[i]) * t) for i in range(3))
        d.line([(x, 0), (x, 12)], fill=c)
        d.line([(x, H - 13), (x, H - 1)], fill=c)
    return img, d


def wrap(d, text, f, width):
    """Word wrap for prose."""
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


def wrap_code(d, line, f, width):
    """Break a command at spaces to fit; continuation lines get a 2-space indent. Never splits a word
    unless the word alone is wider than the panel."""
    out, cur = [], ""
    for tok in line.split(" "):
        t = tok if not cur else cur + " " + tok
        prefix = "  " if out else ""
        if d.textlength(prefix + t, font=f) <= width or not cur:
            cur = t
        else:
            out.append(cur)
            cur = tok
    out.append(cur)
    res = []
    for i, s in enumerate(out):
        s = ("  " + s) if i else s
        while d.textlength(s, font=f) > width:          # hard split a very long token
            n = len(s)
            while n > 1 and d.textlength(s[:n], font=f) > width:
                n -= 1
            res.append(s[:n])
            s = "  " + s[n:]
        res.append(s)
    return res


def draw_code_line(d, x, y, s, f, first_line):
    """Light Dark+ colouring: comment, first word, $vars, -params or /switches, "strings"."""
    if s.lstrip().startswith("#"):
        d.text((x, y), s, font=f, fill=CODE_CMT)
        return
    parts = re.split(r'("[^"]*"|\s+)', s)
    first = first_line
    for p in parts:
        if not p:
            continue
        if p.isspace():
            col = CODE_FG
        elif p.startswith('"'):
            col = CODE_STR
        elif first:
            col, first = CODE_FN, False
        elif p.startswith("$"):
            col = CODE_VAR
        elif re.match(r"^[-/][A-Za-z?]", p):
            col = CODE_PARAM
        else:
            col = CODE_FG
        d.text((x, y), p, font=f, fill=col)
        x += d.textlength(p, font=f)


def fix_number(path):
    """1.2: N from the txt's "FIX NUMBER: N" line (new-format fixes only), else None."""
    try:
        with open(path, encoding="utf-8") as fh:
            m = re.search(r"^FIX NUMBER:\s*(\d+)\s*$", fh.read(), re.M)
    except OSError:
        return None
    return int(m.group(1)) if m else None


def parse_txt(path):
    """Return (title, shell label, [commands], heads_up) from a fix .txt, or None if there's no command block."""
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return None
    title = next((l.split(":", 1)[1].strip() for l in lines if l.startswith("TITLE:")), "")
    try:
        start = lines.index("FACEBOOK CAPTION:")
    except ValueError:
        start = 0
    shell, cmds, heads = "", [], ""
    for i in range(start, len(lines)):
        m = re.match(r"^(Open .+ and run):?\s*$", lines[i].strip())
        if m:
            shell = m.group(1) + ":"
            for l in lines[i + 1:]:
                if not l.strip():
                    break
                cmds.append(l.rstrip())
            break
    for l in lines[start:]:
        if l.startswith("Heads up:"):
            heads = l[len("Heads up:"):].split(" Why it works:")[0].strip()
            break
    return (title, shell, cmds, heads) if cmds else None


def build_card_frame(card_path, out_png):
    """Scene 1: the card at 1040 px wide (96 %), centred in the frame."""
    img, d = base_frame()
    card = Image.open(card_path).convert("RGB")
    cw = 1040
    ch = round(card.height * cw / card.width)
    card = card.resize((cw, ch), Image.LANCZOS)
    x, y = (W - cw) // 2, max(SAFE_TOP - 60, (H - ch) // 2 - 120)
    d.rounded_rectangle([x - 5, y - 5, x + cw + 4, y + ch + 4], radius=14, fill=ACCENT)
    img.paste(card, (x, y))
    img.save(out_png)


def build_code_frame(info, out_png):
    """Scene 2: hook, shell label, the commands large in a Dark+ panel, heads-up. Shrinks the code font until
    everything fits above the bottom safe line."""
    title, shell, cmds, heads = info
    for size in (46, 42, 38, 35, 32, 29, 26):
        img, d = base_frame()
        y = SAFE_TOP
        ft = font(54)
        for l in wrap(d, title.upper(), ft, RIGHT - LEFT):
            d.text((LEFT, y), l, font=ft, fill=(255, 255, 255))
            y += 66
        y += 18
        fs = font(36, "regular")
        d.text((LEFT, y), shell or "Run:", font=fs, fill=GREEN)
        y += 60
        fc = font(size, "mono")
        pad = 34
        inner = RIGHT - LEFT - 2 * pad
        rows = []
        for c in cmds:
            cmt = c.lstrip().startswith("#")
            for j, s in enumerate(wrap_code(d, c, fc, inner)):
                rows.append((s, j == 0, cmt))
        lh = round(size * 1.45)
        top = y
        bottom = top + 56 + pad + lh * len(rows) + pad - (lh - size)
        d.rounded_rectangle([LEFT, top, RIGHT, bottom], radius=20, fill=CODE_BG, outline=ACCENT, width=3)
        for k, col in enumerate(((0xFF, 0x5F, 0x57), (0xFE, 0xBC, 0x2E), (0x28, 0xC8, 0x40))):
            d.ellipse([LEFT + 26 + k * 30, top + 22, LEFT + 44 + k * 30, top + 40], fill=col)
        cy = top + 56 + pad - 10
        for s, first, cmt in rows:
            if cmt:
                d.text((LEFT + pad, cy), s, font=fc, fill=CODE_CMT)
            else:
                draw_code_line(d, LEFT + pad, cy, s, fc, first)
            cy += lh
        y = bottom + 30
        if any(not r[1] and not r[2] for r in rows):   # a command (not a comment) wrapped
            d.text((LEFT, y), "Long commands wrap here. Type each one on one line.", font=font(28, "regular"), fill=MUTED)
            y += 48
        if heads:
            fh = font(34, "regular")
            hl = wrap(d, heads, fh, RIGHT - LEFT - 48)
            box_h = 22 + 40 + 46 * len(hl) + 18
            d.rounded_rectangle([LEFT, y, RIGHT, y + box_h], radius=16, fill=(0xFF, 0xF1, 0xE0))
            d.text((LEFT + 24, y + 20), "HEADS UP", font=font(28), fill=WARN)
            hy = y + 22 + 40
            for l in hl:
                d.text((LEFT + 24, hy), l, font=fh, fill=(0x1E, 0x1E, 0x1E))
                hy += 46
            y += box_h
        if y <= SAFE_BOTTOM:
            break
    # Centre the block vertically in the safe area (between SAFE_TOP and SAFE_BOTTOM).
    shift = max(0, (SAFE_BOTTOM - y) // 2)
    if shift:
        bars, _ = base_frame()
        bars.paste(img.crop((0, SAFE_TOP, W, y + 1)), (0, SAFE_TOP + shift))
        img = bars
    img.save(out_png)
    return size


def build_audio(seconds, out_wav):
    """Intro sting at 0 s, outro sting ending at the last frame. Returns False if the sound can't be made."""
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (here, os.path.join(here, "..", "..", "tools")):
        if os.path.isfile(os.path.join(p, "reel_audio.py")):
            sys.path.insert(0, os.path.abspath(p))
            break
    try:
        import numpy as np
        import reel_audio as ra
    except Exception as e:  # noqa: BLE001
        print(f"note: no stings ({e}); using a silent track", file=sys.stderr)
        return False
    total = np.zeros(int(ra.SR * seconds))
    intro, outro = ra.intro_sting(), ra.outro_sting()
    ra.place(total, intro, 0.0)
    ra.place(total, outro, max(0.0, seconds - len(outro) / ra.SR - 0.05))
    ra.save(out_wav, total)
    return True


def zoom(label_in, label_out, frames, amount):
    # Upscale 2x before zoompan so the slow push-in doesn't shimmer.
    return (f"[{label_in}]scale={W*2}:{H*2},zoompan=z='1+{amount}*on/{frames}':x='iw/2-(iw/zoom/2)'"
            f":y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},format=yuv420p,setsar=1[{label_out}]")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("card")
    ap.add_argument("out")
    ap.add_argument("--seconds", type=float, default=12.0)
    ap.add_argument("--txt", help="fix .txt with the commands (default: card path with .txt)")
    ap.add_argument("--title", help=argparse.SUPPRESS)   # kept so 1.0 command lines still run
    ap.add_argument("--loop", dest="loop", action="store_true", default=None, help="1.2 loop end frame (held 1 s)")
    ap.add_argument("--no-loop", dest="loop", action="store_false", help="1.1 ending")
    ap.add_argument("--fix-no", type=int, help="Fix number for the end frame (default: the txt's FIX NUMBER line)")
    a = ap.parse_args()
    if not 3 <= a.seconds <= 90:
        sys.exit("--seconds must be 3 to 90 (TikTok needs 3+, a Facebook Reel allows up to 90)")
    if not os.path.isfile(a.card):
        sys.exit(f"card not found: {a.card}")
    ff = shutil.which("ffmpeg")
    if not ff:
        sys.exit("ffmpeg not found on PATH (Windows: winget install Gyan.FFmpeg, or the portable zip from gyan.dev)")
    txt = a.txt or os.path.splitext(a.card)[0] + ".txt"
    info = parse_txt(txt)
    two = info is not None and a.seconds >= SCENE1 + 3
    num = a.fix_no or fix_number(txt)
    loop = a.loop if a.loop is not None else num is not None
    hold = 0.0
    tmp = tempfile.mkdtemp(prefix="tc_fixvid_")
    try:
        p1, p2, p3, wav = (os.path.join(tmp, n) for n in ("card.png", "code.png", "hold.png", "audio.wav"))
        build_card_frame(a.card, p1)
        size = build_code_frame(info, p2) if two else None
        if loop:   # 1.2: opening frame + Fix #N + the command + save line
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import loop_frame as lf
            cmds = info[2] if info else []
            lf.with_fix_action(Image.open(p1).convert("RGB"), f"Fix #{num}" if num else "", cmds).save(p3)
            hold = lf.HOLD
        body = a.seconds
        a.seconds = body + hold
        has_audio = build_audio(a.seconds, wav)
        n = int(round(a.seconds * FPS))
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", p1]
        nb = int(round(body * FPS))          # frames before the hold (the 1.1 video)
        if two:
            n1 = int(round((SCENE1 + FADE) * FPS))
            n2 = nb - int(round(SCENE1 * FPS))
            cmd += ["-loop", "1", "-framerate", str(FPS), "-i", p2]
            ai = 2
            fc = (zoom("0:v", "a", n1, 0.03) + ";" + zoom("1:v", "b", n2, 0.02) + ";"
                  f"[a]trim=end_frame={n1}[a2];[b]trim=end_frame={n2}[b2];"
                  f"[a2][b2]xfade=transition=fade:duration={FADE}:offset={SCENE1},format=yuv420p[v]")
        else:
            ai = 1
            fc = zoom("0:v", "v", nb, 0.04)
        if loop:   # crossfade (not to black) into the held opening frame, then stop
            cmd += ["-loop", "1", "-framerate", str(FPS), "-i", p3]
            hi = ai
            ai += 1
            nh = n - nb + int(round(FADE * FPS))
            fc = (fc.rsplit("[v]", 1)[0] + "[pre];"
                  f"[{hi}:v]format=yuv420p,setsar=1,trim=end_frame={nh}[h];"
                  f"[pre][h]xfade=transition=fade:duration={FADE}:offset={body - FADE:.3f},format=yuv420p[v]")
        cmd += ["-i", wav] if has_audio else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        cmd += ["-filter_complex", fc, "-map", "[v]", "-map", f"{ai}:a", "-frames:v", str(n), "-t", f"{a.seconds:.3f}",
                "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "20", "-r", str(FPS),
                "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-shortest",
                "-movflags", "+faststart", a.out]
        subprocess.run(cmd, check=True)
        note = f"card {SCENE1:g} s + commands at {size}px" if two else "card only (no command block found)"
        if loop:
            note += f", loop end frame {hold:g} s" + (f" (Fix #{num})" if num else "")
        print(f"OK {a.out} ({W}x{H}, {a.seconds:g} s, {note}, {'stings' if has_audio else 'silent'})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
