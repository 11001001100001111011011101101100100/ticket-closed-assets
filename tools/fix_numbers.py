"""
Ticket Closed: Fix of the Day numbers ("Fix #N"). Version 1.0 (12/19/2026). Python 3.8+ stdlib only.
SINGLE SOURCE OF TRUTH for fix numbers. Read by fix_data.caption(), fix_manga.py, fix_update_records.py and
build_month_tree.py; ticket_insights (ticket-closed-ops) reads the number back from the posted caption.

How the numbers are counted: Fix #1 is the first Fix of the Day post, 2026-11-22. Every fix after it gets the next
number, one per posted fix, so a number never repeats or skips. Stored explicitly (not derived from the date) because
the posting record cannot prove every day had a fix: Nov 22 to Dec 3, 2026 are "Scheduled/posted (per David)" in
schedule.csv (Meta Business Suite era, no post ids); Dec 4 to Dec 18 have post ids for every day. If a day turns out to
have no fix, take its row out here and renumber only the dates after it that are not posted yet.

Shown only on content built in the new format (golive.is_new("fix", date), from 2027-02-01): caption first line
"Fix #N: <hook>", the card's FIX #N badge, the video's held end frame, and a "FIX NUMBER: N" line in the daily txt.
Already-built fixes (through 2027-01-31) have their number here only; their cards, videos and captions are unchanged.

  python tools/fix_numbers.py                 check the table (1..N, no gaps, no repeats, dates in order)
  python tools/fix_numbers.py --next 2027-02-01   print the number a new fix on that date gets (does not write)
New fixes: add one row per new fix date in order, number = the last number + 1 (or run --next).
"""
import datetime as dt
import sys

FIRST_FIX = "2026-11-22"
FIX_NUMBERS = {
    "2026-11-22": 1, "2026-11-23": 2, "2026-11-24": 3, "2026-11-25": 4, "2026-11-26": 5, "2026-11-27": 6,
    "2026-11-28": 7, "2026-11-29": 8, "2026-11-30": 9, "2026-12-01": 10, "2026-12-02": 11, "2026-12-03": 12,
    "2026-12-04": 13, "2026-12-05": 14, "2026-12-06": 15, "2026-12-07": 16, "2026-12-08": 17, "2026-12-09": 18,
    "2026-12-10": 19, "2026-12-11": 20, "2026-12-12": 21, "2026-12-13": 22, "2026-12-14": 23, "2026-12-15": 24,
    "2026-12-16": 25, "2026-12-17": 26, "2026-12-18": 27, "2026-12-19": 28, "2026-12-20": 29, "2026-12-21": 30,
    "2026-12-22": 31, "2026-12-23": 32, "2026-12-24": 33, "2026-12-25": 34, "2026-12-26": 35, "2026-12-27": 36,
    "2026-12-28": 37, "2026-12-29": 38, "2026-12-30": 39, "2026-12-31": 40, "2027-01-01": 41, "2027-01-02": 42,
    "2027-01-03": 43, "2027-01-04": 44, "2027-01-05": 45, "2027-01-06": 46, "2027-01-07": 47, "2027-01-08": 48,
    "2027-01-09": 49, "2027-01-10": 50, "2027-01-11": 51, "2027-01-12": 52, "2027-01-13": 53, "2027-01-14": 54,
    "2027-01-15": 55, "2027-01-16": 56, "2027-01-17": 57, "2027-01-18": 58, "2027-01-19": 59, "2027-01-20": 60,
    "2027-01-21": 61, "2027-01-22": 62, "2027-01-23": 63, "2027-01-24": 64, "2027-01-25": 65, "2027-01-26": 66,
    "2027-01-27": 67, "2027-01-28": 68, "2027-01-29": 69, "2027-01-30": 70, "2027-01-31": 71,
}


def fix_no(iso):
    """The Fix #N for a fix date, or None when the date has no number yet."""
    return FIX_NUMBERS.get(iso)


def label(iso):
    n = fix_no(iso)
    return f"Fix #{n}" if n else ""


def next_number(iso):
    """Number a NEW fix on `iso` would get: last stored number + 1. Refuses a date that is not after the last one."""
    last = max(FIX_NUMBERS)
    if iso <= last:
        raise ValueError(f"{iso} is not after the last numbered fix {last} (#{FIX_NUMBERS[last]})")
    return FIX_NUMBERS[last] + 1


def check():
    dates = sorted(FIX_NUMBERS)
    nums = [FIX_NUMBERS[d] for d in dates]
    assert dates[0] == FIRST_FIX and nums[0] == 1, "Fix #1 must be the first fix date"
    assert nums == list(range(1, len(nums) + 1)), "numbers must run 1..N in date order with no gap or repeat"
    for d in dates:
        dt.date.fromisoformat(d)
    return len(nums)


check()

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--next":
        print(next_number(sys.argv[2]))
    else:
        last = max(FIX_NUMBERS)
        print(f"fix numbers ok: #1 {FIRST_FIX} .. #{FIX_NUMBERS[last]} {last}")
