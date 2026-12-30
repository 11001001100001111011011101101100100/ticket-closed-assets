"""
Ticket Closed: Daily News card as a vertical video (TikTok, Instagram Reel, Facebook Reel). Version 1.1 (12/19/2026; 1.0 12/13/2026).
Version 1.2 (12/30/2026): entry dates 2027-01-01 and later use the bold look (news_direction_b.py): native
1080x1920 frames with the v2 cast, same timing and sound. Older dates are unchanged.
1.3 (12/30/2026, owner): bold-look videos hold the finished card still (same length and sound). Only the
2027-01-02 entry keeps the panel reveal and fact end frame, as a one-day test until the owner decides.
Same look as the TikTok Fix videos (card nearly full width on navy with the blue-to-green bars) and the same
timing and sound as the 8 PM Reels: headline first, then the customer panel wipes in, then David's panel, then
the expert reaction and the TICKET CLOSED stamp land, then the question end card.

Output: 1080x1920, 9:16, H.264 + AAC, 30 fps, about 12.6 s. Sound: reel_audio.py (original, synthesized).
Needs Pillow, numpy and ffmpeg (same as manga_factory.py). Reads the entry; writes only <out.mp4>.

  python news_to_video.py <tools_dir> <char_dir> <logo_png> <entry.json> <out.mp4>

entry.json = the same keys news_manga.py uses, plus an optional "q" (the end-card question, for example the
caption's question). Without "q" the end card asks "Did this one hit your desk?".
1.1 (12/19/2026, engagement item 3): new-format days (entry "date" YYYY-MM-DD on or after golive news day 2026-12-19,
or "loop": true) end on the opening frame (headline + empty panels) with the one-line fact added (entry "fact", else
"sub"), held 1 s, then stop so playback loops to frame one. No question end card for those. "loop": false keeps 1.0.
"""
import json, os, shutil, subprocess, sys, tempfile

from PIL import Image, ImageDraw

W, H, FPS = 1080, 1920, 30
BG = (0x00, 0x19, 0x4A)
ACCENT = (0x00, 0x5E, 0xFF)
GREEN = (0x03, 0xC2, 0x52)
CARD_W, CARD_Y = 1040, 230                  # same spot as fix_to_video.py scene 1
DURS = [2.0, 2.3, 2.6, 3.3, 2.4]            # headline, customer, David, stamp + expert, end card
FADE = 0.35
DEFAULT_Q = "Did this one hit your desk?"
REVEAL_DAYS = ("2027-01-02",)               # bold-look dates that keep the panel reveal; all others hold still


def frame_with_card(card):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for x in range(W):                      # blue-to-green bars, top and bottom (Chat gradient)
        t = x / (W - 1)
        c = tuple(int(ACCENT[i] + (GREEN[i] - ACCENT[i]) * t) for i in range(3))
        d.line([(x, 0), (x, 12)], fill=c)
        d.line([(x, H - 13), (x, H - 1)], fill=c)
    ch = round(card.height * CARD_W / card.width)
    card = card.resize((CARD_W, ch), Image.LANCZOS)
    x = (W - CARD_W) // 2
    d.rounded_rectangle([x - 5, CARD_Y - 5, x + CARD_W + 4, CARD_Y + ch + 4], radius=14, fill=ACCENT)
    img.paste(card, (x, CARD_Y))
    return img


def build(tools_dir, char_dir, logo_path, e, out_mp4):
    sys.path.insert(0, tools_dir)
    try:  # 12/19/2026: warn (never stop) when the end-card question breaks the lived-moment rule
        from caption_rules import question_problems
        bad = question_problems(e.get("q") or "")
        if bad:
            print(f"QUESTION CHECK: {'; '.join(bad)}: {e.get('q')!r} (see tools/caption_rules.py)", file=sys.stderr)
    except ImportError:
        pass
    import manga_factory as mf
    import news_manga as nm
    import news_direction_b as nb
    import reel_audio as ra
    bold = nb.active(e)
    logo = Image.open(logo_path).convert("RGB")
    tmp = tempfile.mkdtemp(prefix="tc_newsvid_")
    try:
        frames = []
        for st in range(4):
            p = os.path.join(tmp, f"s{st}.png")
            (nb.card(e, st, tall=True) if bold else frame_with_card(nm.render(mf, e, char_dir, logo, st))).save(p)
            frames.append(p)
        p = os.path.join(tmp, "s4.png")
        loop = e.get("loop")
        if loop is None:
            from golive import is_new
            loop = bool(e.get("date")) and is_new("news", str(e["date"]))
        if loop:   # 1.1: opening frame + the one-line fact, held 1 s, no end card
            import loop_frame as lf
            add_fact = nb.fact_frame if bold else lf.with_action
            add_fact(Image.open(frames[0]).convert("RGB"), e.get("fact") or e["sub"]).save(p)
            durs = DURS[:4] + [lf.HOLD]
        else:
            mf.end_card(dict(q=e.get("q") or DEFAULT_Q), logo).save(p)
            durs = DURS
        frames.append(p)
        total = sum(durs) + FADE
        t1, t2, t3, t4 = durs[0], sum(durs[:2]), sum(durs[:3]), sum(durs[:4])
        end_at = max(t3 + 0.3, total - len(ra.outro_sting()) / ra.SR - 0.05) if loop else t4
        wav = os.path.join(tmp, "a.wav")
        ra.save(wav, ra.reel_mix(total, panel_times=(t1, t2), stamp_at=t3 - 0.1, end_at=end_at))
        if bold and str(e.get("date") or "") not in REVEAL_DAYS:   # finished card (stage 3) held for the whole video
            frames = [frames[3]] * len(frames)                     # same graph, so same length and sound
            print("STATIC VIDEO: the finished card is held on every frame (panel reveal only on "
                  + ", ".join(REVEAL_DAYS) + "). The last frame is the card, not a fact panel; that is expected.")
        args = ["ffmpeg", "-v", "error", "-y"]
        for f, t in zip(frames, durs):
            args += ["-loop", "1", "-framerate", str(FPS), "-t", str(t + FADE), "-i", f]
        args += ["-i", wav]
        chain, last, off = [], "[0:v]", 0.0
        for i in range(1, len(frames)):
            off += durs[i - 1]
            tr = "wipedown" if i in (1, 2) else "fade"
            chain.append(f"{last}[{i}:v]xfade=transition={tr}:duration={FADE}:offset={off:.2f}[v{i}]")
            last = f"[v{i}]"
        args += ["-filter_complex", ";".join(chain) + f";{last}format=yuv420p[out]", "-map", "[out]",
                 "-map", f"{len(frames)}:a", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "21",
                 "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out_mp4]
        subprocess.run(args, check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out_mp4


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    tools_dir, char_dir, logo_path, entry_path, out_mp4 = sys.argv[1:6]
    with open(entry_path, encoding="utf-8") as fh:
        entry = json.load(fh)
    print("OK", build(os.path.abspath(tools_dir), char_dir, logo_path, entry, out_mp4))
