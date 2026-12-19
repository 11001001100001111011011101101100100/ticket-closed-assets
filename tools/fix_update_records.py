"""Refresh Fix of the Day records from fix_data.py + fix_data_new.py without touching anything else (added 2026-12-10).
For each fix in the date range: rewrites the TITLE line and the FACEBOOK / INSTAGRAM caption blocks of
<year>/<MM-Month>/daily-fix/<date>_fix.txt, and the Facebook/Instagram caption columns of that day's
"Fix of the Day" row in the month schedule.csv. Status and Notes columns are kept. Rows already marked POSTED are skipped.
12/19/2026: on new-format fixes (golive.is_new, 2027-02-01 on) also writes a "FIX NUMBER: N" line after TITLE
(from fix_numbers.py) and the PINNED COMMENT block (pinned_comment.py); older txt files are unchanged.
Run from the repo root: python tools/fix_update_records.py . 2026-12-11 2027-01-31
Then rebuild the cards: python tools/fix_manga.py . <char_dir> <dates...>"""
import calendar, csv, datetime, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix_data import FIXES, caption, title, shown_number
from fix_data_new import FIXES_NEW


def month_dir(root, iso):
    d = datetime.date.fromisoformat(iso)
    return os.path.join(root, str(d.year), f"{d.month:02d}-{calendar.month_name[d.month]}")


def update_txt(path, f):
    s = open(path, encoding="utf-8").read()
    s = re.sub(r"^TITLE: .*$", lambda m: "TITLE: " + title(f), s, count=1, flags=re.M)
    num = shown_number(f)
    if num:
        line = "FIX NUMBER: " + num.split("#")[1]
        if re.search(r"^FIX NUMBER: .*$", s, re.M):
            s = re.sub(r"^FIX NUMBER: .*$", line, s, count=1, flags=re.M)
        else:
            s = re.sub(r"^(TITLE: .*)$", lambda m: m.group(1) + "\n" + line, s, count=1, flags=re.M)
    head, sep, _ = s.partition("FACEBOOK CAPTION:\n")
    if not sep:
        raise ValueError(f"no FACEBOOK CAPTION block in {path}")
    s = head + sep + caption(f) + "\n\nINSTAGRAM CAPTION:\n" + caption(f, True) + "\n"
    if num:   # 12/19/2026: new-format fixes also get the PINNED COMMENT block (context line + the command)
        import pinned_comment as pc
        s = pc.insert_block(s, pc.for_fix(f))
    open(path, "w", encoding="utf-8", newline="\n").write(s)


def main(root, first, last):
    fixes = [f for f in FIXES + FIXES_NEW if first <= f["date"] <= last]
    by_month = {}
    for f in fixes:
        md = month_dir(root, f["date"])
        update_txt(os.path.join(md, "daily-fix", f"{f['date']}_fix.txt"), f)
        by_month.setdefault(md, {})[f["date"]] = f
    for md, fs in sorted(by_month.items()):
        p = os.path.join(md, "schedule.csv")
        rows = list(csv.reader(open(p, encoding="utf-8-sig")))
        n = 0
        for r in rows[1:]:
            f = fs.get(r[0])
            if f is None or r[3] != "Fix of the Day" or r[8].upper().startswith("POSTED"):
                continue
            r[6], r[7] = caption(f), caption(f, True)
            n += 1
        with open(p, "w", encoding="utf-8-sig", newline="") as fh:
            csv.writer(fh).writerows(rows)
        print(os.path.relpath(p, root), "fix rows updated:", n)
    print("txt updated:", len(fixes), first, last)


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3])
