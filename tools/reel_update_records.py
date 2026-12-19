"""
Ticket Closed: new-format records for already-built 8 PM Reels (engagement rebuild). Version 1.0 (12/18/2026).
Python 3.8+ stdlib only. Added when David asked (12/18/2026 10:09 PM ET) to rebuild Dec 19 2026 to Jan 31 2027 in the
new format instead of waiting for Feb 1.

For each Reel date that golive.is_new("reel", date) says is new-format:
  - caption line 1 becomes cast_bible.caption_first_line(customer, hook): "CHAD vs. DAVID: <hook>"
    (hook = the caption's current first line, with an older "X vs. DAVID: " prefix removed)
  - the closing question line becomes manga_data's q (lived-moment rule, caption_rules.require_ok already passed)
  - the hashtags stay as they are
  - STYLE line names the customer from the cast bible; a PINNED COMMENT block (the question) goes before the caption
  - the month schedule.csv "Reel" row gets the same caption in both caption columns. Status columns are never touched;
    a row whose Facebook or Instagram status starts with POSTED is skipped.
Run after manga_factory.py rebuilt the videos:
  python tools/reel_update_records.py <repo_root> YYYY-MM-DD [...]       (or --from A --to B)
"""
import argparse, csv, datetime as dt, io, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from golive import is_new  # noqa: E402
import cast_bible as cb  # noqa: E402
import pinned_comment as pc  # noqa: E402
from manga_data import ENTRIES  # noqa: E402
from manga_factory import month_dir  # noqa: E402

CAP_MARK = "CAPTION (Facebook and Instagram):"
FOLLOW = " \U0001F447 Follow for daily IT memes!"
VS_PREFIX = re.compile(r"^[A-Z][A-Za-z]+ vs\. DAVID:\s*")


def new_caption(old, e):
    """Rebuild the caption from its own hook and hashtags plus the entry's customer and question."""
    blocks = [b.strip() for b in re.split(r"\n\s*\n", old.strip()) if b.strip()]
    if len(blocks) < 3:
        raise ValueError(f"reel {e['date']}: caption has {len(blocks)} blocks, expected hook / question / hashtags")
    hook = VS_PREFIX.sub("", blocks[0].splitlines()[0]).strip()
    tags = blocks[-1]
    if not tags.startswith("#"):
        raise ValueError(f"reel {e['date']}: last caption block is not the hashtags")
    first = cb.caption_first_line(e["customer"], hook)
    return f"{first}\n\n{e['q']}{FOLLOW}\n\n{tags}"


def update_txt(root, e):
    p = os.path.join(month_dir(root, e["date"]), "daily-reel", f"{e['date']}_reel.txt")
    txt = open(p, encoding="utf-8-sig").read()
    if CAP_MARK not in txt:
        raise ValueError(f"{p}: no '{CAP_MARK}' block")
    head, old = txt.split(CAP_MARK, 1)
    cap = new_caption(old, e)
    head = re.sub(r"^STYLE: .*$", f"STYLE: manga <NAME> vs. DAVID (tools/manga_factory.py + manga_data.py), customer "
                  f"{e['customer']} (cast bible), new format rebuilt 2026-12-18", head, count=1, flags=re.M)
    out = head.rstrip("\n") + "\n\n" + CAP_MARK + "\n" + cap + "\n"
    out = pc.insert_block(out, pc.for_question(e["q"]))
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(out)
    return cap


def update_csv(root, caps):
    by_md = {}
    for iso, cap in caps.items():
        by_md.setdefault(month_dir(root, iso), {})[iso] = cap
    skipped = []
    for md, done in by_md.items():
        path = os.path.join(md, "schedule.csv")
        raw = open(path, encoding="utf-8-sig", newline="").read()
        rows = list(csv.reader(io.StringIO(raw)))
        hdr = rows[0]
        ci = {k: hdr.index(k) for k in ("Date", "Slot", "Facebook caption", "Instagram caption", "Facebook status",
                                        "Instagram status")}
        hit = set()
        for r in rows[1:]:
            iso = r[ci["Date"]]
            if iso in done and r[ci["Slot"]] == "Reel":
                hit.add(iso)
                if r[ci["Facebook status"]].startswith("POSTED") or r[ci["Instagram status"]].startswith("POSTED"):
                    skipped.append(iso)
                    continue
                r[ci["Facebook caption"]] = r[ci["Instagram caption"]] = done[iso]
        miss = set(done) - hit
        if miss:
            raise SystemExit(f"no Reel row in {path} for {sorted(miss)}")
        out = io.StringIO()
        csv.writer(out, lineterminator="\r\n" if "\r\n" in raw else "\n").writerows(rows)
        with open(path, "w", encoding="utf-8-sig", newline="") as fh:
            fh.write(out.getvalue())
    return skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description="New-format captions/records for already-built Reels.")
    ap.add_argument("root")
    ap.add_argument("dates", nargs="*")
    ap.add_argument("--from", dest="d_from")
    ap.add_argument("--to", dest="d_to")
    a = ap.parse_args(argv)
    want = set(a.dates)
    caps = {}
    for e in ENTRIES:
        iso = e["date"]
        if want and iso not in want:
            continue
        if not want and not (a.d_from and a.d_to and a.d_from <= iso <= a.d_to):
            continue
        if not is_new("reel", iso):
            print("skip (not new-format)", iso)
            continue
        caps[iso] = update_txt(a.root, e)
        print("reel record", iso, e["customer"])
    skipped = update_csv(a.root, caps) if caps else []
    for iso in skipped:
        print("schedule.csv row already POSTED, caption left as posted:", iso)
    return 0


if __name__ == "__main__":
    sys.exit(main())
