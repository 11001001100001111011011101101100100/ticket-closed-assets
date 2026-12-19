"""
Ticket Closed: PINNED COMMENT text for each day's caption .txt (engagement item 4). Version 1.0 (12/19/2026).
Python 3.8+ stdlib only. Prepares TEXT ONLY. Nothing here posts, comments or pins anything: posting a pinned comment
waits for David's decision on the mechanism (ticket-closed-ops docs/engagement-changes.md, "Pinned comment options").
A pinned comment is page-authored content, not a reply, so it never goes through or around the Hermes Replies
approval gate.

What the comment says, per slot:
  fix        one short line of context, then the command(s) as plain copy-paste text
             ("Fix #72. Open PowerShell and run:" + the code lines, "# Run ..." helper lines dropped)
  news       the one-line fact + the source name ("Fixed in 9.6.0. Old snapshots stay unverified. Source: Elastic")
  meme/reel  the closing question, repeated

Where it goes: a block in the day's txt, placed BEFORE the first caption marker so no caption parser ever reads it
(TicketPost / tc-content-check stop FB/IG blocks at the next "WORD:" line, tiktok_pack reads the meme/reel caption to
the end of the file, tiktok_news_row and Muse read IG CAPTION up to POST STATUS):

    PINNED COMMENT:
    <text>

    FACEBOOK CAPTION:          (or FB CAPTION:, or CAPTION (Facebook and Instagram):)

and, where applicable, the "Pinned comment" column of the month tiktok.csv (tiktok_pack.py / tiktok_news_row.py).

  python tools/pinned_comment.py <repo_root> [--write] [--slots meme,fix,reel] YYYY-MM-DD [...]
      prints the pinned comment for each slot and date from the day's txt (and fix data); --write puts the block
      into the txt (replacing an older block). New-format builds (golive.is_new) call this; already-built dates are
      only touched when you run it with --write on purpose.
"""
import argparse, calendar, datetime as dt, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

MARK = "PINNED COMMENT:"
CAPTION_MARK = re.compile(r"^(FB CAPTION:|FACEBOOK CAPTION:|IG CAPTION:|INSTAGRAM CAPTION:|CAPTION \(Facebook and "
                          r"Instagram\):)\s*$", re.M)
BLOCK = re.compile(r"^PINNED COMMENT:\s*\n(.*?)(?:\n\s*\n|\Z)", re.M | re.S)
FOLDERS = {"news": ("daily-news", "_news.txt"), "meme": ("daily-meme", "_meme.txt"),
           "fix": ("daily-fix", "_fix.txt"), "reel": ("daily-reel", "_reel.txt")}
MAX_LEN = 1000                       # far under every platform's comment limit; keeps it a comment, not an essay


def clean(text):
    """No links, @mentions or dashes in page text (brand rules); one trailing newline trimmed."""
    text = re.sub(r"https?://\S+|\bwww\.\S+", "", text)
    text = re.sub(r"(?<![\w@])@([A-Za-z0-9_.]{2,})", r"\1", text)
    text = text.replace("\u2014", ",").replace("\u2013", ",")
    return "\n".join(l.rstrip() for l in text.strip().splitlines())[:MAX_LEN]


def for_question(q):
    return clean(q.replace("\U0001F447", "").replace("Follow for daily IT memes!", ""))


def for_news(fact, source_name):
    fact = fact.strip().rstrip(".") + "."
    return clean(f"{fact} Source: {source_name.strip()}" if source_name else fact)


def for_fix(f):
    """From a fix_data entry: context line + code lines (helper comment lines dropped)."""
    from fix_data import shown_number
    num = shown_number(f)
    code = [l for l in f["code"] if not l.startswith("# Run ")]
    ctx = f["runin"]
    return clean((f"{num}. " if num else "") + ctx + "\n" + "\n".join(code))


def closing_question(caption):
    from caption_rules import closing_question as cq
    return cq(caption)


def read_block(txt):
    """The PINNED COMMENT text from a daily txt, or ''."""
    m = BLOCK.search(txt or "")
    return m.group(1).strip() if m else ""


def insert_block(txt, text):
    """Put (or replace) the PINNED COMMENT block right before the first caption marker. Returns the new txt."""
    body = re.sub(r"^PINNED COMMENT:\s*\n.*?(?:\n\s*\n|\Z)", "", txt, count=1, flags=re.M | re.S)
    m = CAPTION_MARK.search(body)
    block = f"{MARK}\n{text.strip()}\n\n"
    if not m:
        return body.rstrip("\n") + "\n\n" + block.rstrip("\n") + "\n"
    head = body[:m.start()]
    if head and not head.endswith("\n\n"):
        head = head.rstrip("\n") + "\n\n"
    return head + block + body[m.start():]


def month_dir(root, iso):
    d = dt.date.fromisoformat(iso)
    return os.path.join(root, str(d.year), f"{d.month:02d}-{calendar.month_name[d.month]}")


def txt_path(root, slot, iso):
    folder, suf = FOLDERS[slot]
    return os.path.join(month_dir(root, iso), folder, iso + suf)


def caption_of(txt, slot):
    if slot in ("meme", "reel"):
        return txt.split("CAPTION (Facebook and Instagram):", 1)[-1] if "CAPTION (Facebook" in txt else ""
    m = re.search(r"^(?:FACEBOOK|FB) CAPTION:\s*\n(.*?)(?:^[A-Z][A-Z /]{2,40}:|\Z)", txt, re.M | re.S)
    return m.group(1) if m else ""


def for_day(root, slot, iso):
    """Pinned comment text for one slot and date from the repo, or '' when there is nothing to build it from."""
    p = txt_path(root, slot, iso)
    if not os.path.isfile(p):
        return ""
    txt = open(p, encoding="utf-8-sig").read()
    if slot == "fix":
        from fix_data import FIXES
        from fix_data_new import FIXES_NEW
        f = next((x for x in FIXES + FIXES_NEW if x["date"] == iso), None)
        if f:
            return for_fix(f)
    if slot == "news":
        fact = re.search(r"^FACT:\s*(.+)$", txt, re.M)
        src = re.search(r"^SOURCE NAME:\s*(.+)$", txt, re.M)
        return for_news(fact.group(1), src.group(1) if src else "") if fact else read_block(txt)
    q = closing_question(caption_of(txt, slot))
    return for_question(q) if q else ""


def write_day(root, slot, iso, text=None):
    p = txt_path(root, slot, iso)
    text = text if text is not None else for_day(root, slot, iso)
    if not text or not os.path.isfile(p):
        return False
    txt = open(p, encoding="utf-8-sig").read()
    new = insert_block(txt, text)
    if new != txt:
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(new)
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="Prepare the PINNED COMMENT text (text only; never posts).")
    ap.add_argument("root")
    ap.add_argument("dates", nargs="+")
    ap.add_argument("--write", action="store_true", help="put the block into each txt")
    ap.add_argument("--slots", default="meme,fix,reel")
    a = ap.parse_args(argv)
    for iso in a.dates:
        dt.date.fromisoformat(iso)
        for slot in [s.strip() for s in a.slots.split(",") if s.strip()]:
            text = for_day(a.root, slot, iso)
            print(f"== {iso} {slot}\n{text or '(nothing to build it from)'}")
            if a.write and text:
                write_day(a.root, slot, iso, text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
