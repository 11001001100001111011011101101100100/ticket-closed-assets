"""
Ticket Closed: turn a Fix of the Day card (1080x1350 JPG) into a vertical video for TikTok, Reels and Shorts.
Version 1.0 (12/12/2026). Python 3.8+ with Pillow, plus ffmpeg on PATH (both free). numpy only for the sound.

Output: 1080x1920, 9:16, H.264 + AAC, 30 fps, 10 s by default (3 to 90 s allowed, so it fits TikTok, an Instagram
Reel and a Facebook Reel). The card sits at 720x900 inside the area that TikTok, Reels and Shorts leave uncovered
(top 300 px and bottom 690 px stay clear of the card), with a slow push-in so the feed treats it as video.
Sound: the Ticket Closed intro and outro stings from reel_audio.py (original, synthesized, nothing to license).
If reel_audio.py or numpy is missing, the video gets a silent track instead.

  python fix_to_video.py <card.jpg> <out.mp4> [--seconds 10] [--title "SAVE THIS FIX FOR LATER"]

Read-only on the card; writes only <out.mp4> (and a temp folder it deletes).
"""
import argparse, os, shutil, subprocess, sys, tempfile, wave

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
CARD_W, CARD_H, CARD_X, CARD_Y = 720, 900, 180, 300
BG = (0x00, 0x19, 0x4A)        # Chat theme BackgroundColor
ACCENT = (0x00, 0x5E, 0xFF)    # AccentColor
GREEN = (0x03, 0xC2, 0x52)     # SuccessColor / GradientEndColor
MUTED = (0xB3, 0xBD, 0xD0)     # MutedTextColor


def font(size, bold=True):
    names = (["Inter-Bold.ttf", "DejaVuSans-Bold.ttf", "segoeuib.ttf", "arialbd.ttf"] if bold
             else ["Inter-Regular.ttf", "DejaVuSans.ttf", "segoeui.ttf", "arial.ttf"])
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default()


def build_frame(card_path, title, out_png):
    """One still frame: navy background, gradient bars, title above the card, card inside the safe area."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for x in range(W):                                   # blue-to-green bars, top and bottom (Chat gradient)
        t = x / (W - 1)
        c = tuple(int(ACCENT[i] + (GREEN[i] - ACCENT[i]) * t) for i in range(3))
        d.line([(x, 0), (x, 12)], fill=c)
        d.line([(x, H - 13), (x, H - 1)], fill=c)
    f = font(46)
    tw = d.textlength(title, font=f)
    d.text(((W - tw) / 2, 228), title, font=f, fill=(255, 255, 255))
    card = Image.open(card_path).convert("RGB")
    card = card.resize((CARD_W, CARD_H), Image.LANCZOS)
    d.rounded_rectangle([CARD_X - 6, CARD_Y - 6, CARD_X + CARD_W + 5, CARD_Y + CARD_H + 5], radius=18, fill=ACCENT)
    img.paste(card, (CARD_X, CARD_Y))
    f2 = font(34, bold=False)
    tag = "Ticket Closed: IT Memes"
    d.text(((W - d.textlength(tag, font=f2)) / 2, CARD_Y + CARD_H + 40), tag, font=f2, fill=MUTED)
    img.save(out_png)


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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("card")
    ap.add_argument("out")
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--title", default="SAVE THIS FIX FOR LATER")
    a = ap.parse_args()
    if not 3 <= a.seconds <= 90:
        sys.exit("--seconds must be 3 to 90 (TikTok needs 3+, a Facebook Reel allows up to 90)")
    if not os.path.isfile(a.card):
        sys.exit(f"card not found: {a.card}")
    ff = shutil.which("ffmpeg")
    if not ff:
        sys.exit("ffmpeg not found on PATH (Windows: winget install Gyan.FFmpeg, or the portable zip from gyan.dev)")
    tmp = tempfile.mkdtemp(prefix="tc_fixvid_")
    try:
        png, wav = os.path.join(tmp, "frame.png"), os.path.join(tmp, "audio.wav")
        build_frame(a.card, a.title, png)
        has_audio = build_audio(a.seconds, wav)
        n = int(round(a.seconds * FPS))
        # Upscale 2x before zoompan so the slow push-in (1.00 -> 1.04) doesn't shimmer.
        vf = (f"scale={W*2}:{H*2},zoompan=z='1+0.04*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
              f":d={n}:s={W}x{H}:fps={FPS},format=yuv420p")
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", png]
        cmd += ["-i", wav] if has_audio else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        cmd += ["-vf", vf, "-frames:v", str(n), "-t", f"{a.seconds:.3f}",
                "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "20", "-r", str(FPS),
                "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-shortest",
                "-movflags", "+faststart", a.out]
        subprocess.run(cmd, check=True)
        print(f"OK {a.out} ({W}x{H}, {a.seconds:g} s, {'stings' if has_audio else 'silent'})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
