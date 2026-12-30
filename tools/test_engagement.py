"""
Ticket Closed: offline checks for the engagement changes (12/19/2026). Python 3.8+ stdlib only; reads the repo,
writes only to a temp folder. No ffmpeg or Pillow needed (video frames were checked by hand, see the ops report).

  python tools/test_engagement.py [<repo_root>]        exit 0 = all pass

Covers: the question rule (item 1), fix numbers (item 2), and that a PINNED COMMENT block (item 4) changes nothing
any caption reader returns: TicketPost / tc-content-check (FB/IG blocks), tiktok_pack (fix and meme/reel captions),
tiktok_news_row and Muse (IG CAPTION up to POST STATUS), fix_to_video (commands), build_month_tree (schedule rows).
Item 5 (cast bible) adds its own checks when tools/cast_bible.py is present.
News caption order (caption_rules 1.1, 12/19/2026): hook first, satire line before the hashtags; every caption reader
(TicketPost, tiktok_news_row, the closing-question check) still returns the right text.
"""
import importlib.util, os, re, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
fails = 0


def ok(cond, msg):
    global fails
    print(("PASS " if cond else "FAIL ") + msg)
    fails += 0 if cond else 1


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---- item 1: question rule
import caption_rules as cr  # noqa: E402
for g in cr.GOOD:
    ok(cr.question_problems(g) == [], f"good question passes: {g}")
for b in cr.BAD:
    ok(bool(cr.question_problems(b)), f"bad question flagged: {b} -> {cr.question_problems(b)}")
try:
    cr.require_ok("reel", "2027-02-05", "Do you prefer tabs or spaces?")
    ok(False, "new-format entry with a bad question is refused")
except ValueError:
    ok(True, "new-format entry with a bad question is refused")
ok(cr.require_ok("reel", "2026-12-15", "Do you prefer tabs or spaces?"), "already-built date is left as built")

# ---- item 2: fix numbers
import fix_numbers as fn  # noqa: E402
ok(fn.check() == len(fn.FIX_NUMBERS) and fn.fix_no(fn.FIRST_FIX) == 1, "fix numbers run 1..N from the first fix")
ok(fn.next_number("2027-02-01") == max(fn.FIX_NUMBERS.values()) + 1, "next fix number is last + 1")
from fix_data import caption, FIXES  # noqa: E402
from fix_data_new import FIXES_NEW  # noqa: E402
ok(all(not caption(f).startswith("Fix #") for f in FIXES + FIXES_NEW if f["date"] < "2026-12-19"),
   "fix captions before the 12/19 go-live carry no number")
ok(all(caption(f).startswith(f"Fix #{fn.fix_no(f['date'])}: ") for f in FIXES + FIXES_NEW if f["date"] >= "2026-12-19"),
   "fix captions from 12/19 start with 'Fix #N: ' (Dec 19 = #28)")

# ---- item 4: pinned comment block is invisible to every caption reader
import pinned_comment as pc  # noqa: E402
tp = load("ticketpost")
tnr = load("tiktok_news_row")
tpk = load("tiktok_pack")
ftv = load("fix_to_video")


def readers(path, slot):
    txt = open(path, encoding="utf-8").read()
    out = {"ticketpost": tp.parse_txt_captions(txt)}
    if slot == "news":
        out["news_row_ig"] = tnr.ig_caption(txt)
    if slot in ("fix", "meme", "reel"):
        out["tiktok"] = tpk.tiktok_caption("Fix of the Day" if slot == "fix" else "Reel", txt)
    if slot == "fix":
        out["fix_video"] = ftv.parse_txt(path)
    if slot in ("meme", "reel"):
        out["month_tree"] = txt.split("CAPTION (Facebook and Instagram):\n", 1)[-1].strip()
    else:
        m = re.search(r"(?:FACEBOOK CAPTION|FB CAPTION):\n(.*?)\n\n(?:INSTAGRAM|IG) CAPTION:\n(.*?)(?:\n\n[A-Z ]+:|\Z)",
                      txt, re.S)
        out["month_tree"] = m.groups() if m else None
    return out


SAMPLES = [("news", "2026/12-December/daily-news/2026-12-18_news.txt", "Fixed in 9.6.0. Old snapshots stay unverified. Source: Elastic"),
           ("fix", "2026/12-December/daily-fix/2026-12-19_fix.txt", None),
           ("meme", "2026/12-December/daily-meme/2026-12-19_meme.txt", None),
           ("reel", "2026/12-December/daily-reel/2026-12-19_reel.txt", None)]
tmp = tempfile.mkdtemp(prefix="tc_eng_")
try:
    for slot, rel, text in SAMPLES:
        src = os.path.join(ROOT, rel)
        if not os.path.isfile(src):
            ok(False, f"sample missing: {rel}")
            continue
        dst = os.path.join(tmp, os.path.basename(rel))
        shutil.copy(src, dst)
        before = readers(dst, slot)
        if text is None:
            iso = os.path.basename(rel)[:10]
            text = pc.for_day(ROOT, slot, iso)
        new = pc.insert_block(open(dst, encoding="utf-8").read(), text)
        open(dst, "w", encoding="utf-8").write(new)
        after = readers(dst, slot)
        ok(pc.read_block(new) == text.strip(), f"{slot}: block reads back ({text.splitlines()[0][:50]})")
        ok(new.index("PINNED COMMENT:") < pc.CAPTION_MARK.search(new).start(), f"{slot}: block sits before the captions")
        for k in before:
            ok(before[k] == after[k], f"{slot}: {k} reader unchanged by the block")
        again = pc.insert_block(new, text)
        ok(again == new, f"{slot}: writing the block twice gives one block")
    fixtext = pc.for_day(ROOT, "fix", "2026-12-19")
    ok(fixtext.startswith("Fix #28. Open PowerShell as Administrator and run:") and "Restart-NetAdapter" in fixtext,
       "fix pinned comment = context line + the command")
    ok(pc.for_day(ROOT, "reel", "2026-12-19") == "When did you last test your backups?", "reel pinned comment = the question")
    ok("http" not in pc.for_news("Patched today", "https://example.com Vendor"), "pinned text drops links")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# ---- news caption order (caption_rules 1.1): hook first, satire line right before the hashtags
NEWS_AFTER = ("An Edge update broke inbound Zoom Contact Center calls. The fix was another Edge update.\n\n"
              "TYLER vs. DAVID. From Dec 15, some Windows users of Zoom Contact Center could not accept inbound calls. "
              "David: \"Tyler, Edge WebView2 broke it. Install 159.0.4402.70.\" Ticket closed.\n\n"
              "How many calls has a bad update made you miss?\nFollow for daily IT memes!\n\n"
              "Satire from Ticket Closed: Daily News.\n\n#TicketClosed #ITMemes #Satire #Zoom #MicrosoftEdge #HelpDesk")
ok(cr.news_caption_problems(NEWS_AFTER) == [], f"news: new order passes {cr.news_caption_problems(NEWS_AFTER)}")
old_path = os.path.join(ROOT, "2026/12-December/daily-news/2026-12-19_news.txt")
if os.path.isfile(old_path):
    old_fb = tp.parse_txt_captions(open(old_path, encoding="utf-8").read())["facebook"]
    ok(any("starts with the satire line" in x for x in cr.news_caption_problems(old_fb)),
       "news: the old order (Dec 19 caption, satire line first) is flagged")
ok(any("missing" in x for x in cr.news_caption_problems(NEWS_AFTER.replace("Satire from Ticket Closed: Daily News.\n\n", ""))),
   "news: a caption without the satire line is flagged")
ok(any("more than once" in x for x in cr.news_caption_problems("Satire from Ticket Closed: Daily News. " + NEWS_AFTER)),
   "news: the satire line twice is flagged")
ok(any("not a hook" in x for x in cr.news_caption_problems(NEWS_AFTER.split("\n\n", 1)[1])), "news: no hook line is flagged")
ok(cr.closing_question(NEWS_AFTER) == "How many calls has a bad update made you miss?" and
   cr.caption_question_problems(NEWS_AFTER) == [], "news: the closing question is still found and passes")
news_txt = ("DATE: 2026-12-20\nHEADLINE: TEST\n\nPINNED COMMENT:\nFixed in 159.0.4402.70. Source: Zoom\n\n"
            "FB CAPTION:\n" + NEWS_AFTER + "\n\n\nIG CAPTION:\n" + NEWS_AFTER + " #ITSupport #SysAdmin\n\n\n"
            "POST STATUS: Queued for TicketPost (Google VM)\nTikTok: manual (David)\n")
caps = tp.parse_txt_captions(news_txt)
ok(caps.get("facebook") == NEWS_AFTER and caps.get("instagram") == NEWS_AFTER + " #ITSupport #SysAdmin",
   "news: TicketPost reads both captions whole (hook first, satire line before the hashtags)")
ok(any("#Satire missing" in x for x in cr.news_caption_problems(NEWS_AFTER.replace("#Satire ", ""))), "news: missing #Satire flagged")
ok(any("TicketPost" in x for x in cr.news_caption_problems("BREAKING: " + NEWS_AFTER)),
   "news: a hook that starts 'BREAKING:' is flagged (TicketPost would cut the caption there)")
tt = tnr.tiktok_caption(tnr.ig_caption(news_txt))
ok(tt.startswith("An Edge update") and "Satire from Ticket Closed: Daily News." in tt and "#TechTok" in tt.splitlines()[-1],
   "news: TikTok caption = IG caption + #TechTok, satire line kept before the hashtags")

# ---- item 5: cast bible (when present)
if os.path.isfile(os.path.join(HERE, "cast_bible.py")):
    cb = load("cast_bible")
    ok(4 <= len(cb.CUSTOMERS) <= 6, f"cast: {len(cb.CUSTOMERS)} customers (4-6)")
    ok(cb.check() is None, "cast bible self-check")
    for topic, want in cb.EXAMPLES:
        ok(cb.pick(topic) == want, f"cast pick '{topic}' -> {cb.pick(topic)} (want {want})")
    for topic, want in cb.NEWS_EXAMPLES:
        ok(cb.news_pick(topic) == want, f"news pick '{topic}' -> {cb.news_pick(topic)} (want {want})")
    import datetime as _dt
    vpn = "The VPN keeps dropping"
    ok(cb.cli_pick("Cloud outage", _dt.date(2026, 12, 31)) == cb.pick("Cloud outage")
       and cb.cli_pick("Nothing matches here", _dt.date(2026, 12, 31)) == cb.DEFAULT,
       "news pick: Dec 31 keeps the old pick")
    ok(cb.cli_pick("Nothing matches here", _dt.date(2027, 1, 1)) == "chad"
       and cb.cli_pick(vpn, _dt.date(2027, 1, 1)) == "sam", "news pick: Jan 1 on defaults to Chad")
    ok(cb.vs_line("brenda") == "BRENDA vs. DAVID", "caption names the customer as 'BRENDA vs. DAVID'")

print(f"FAILS: {fails}")
sys.exit(1 if fails else 0)
