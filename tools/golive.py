"""
Ticket Closed: go-live dates for the engagement changes (David approved all five at once on 12/18/2026).
Version 1.0 (12/19/2026). Python 3.8+ stdlib only. Imported by the builders; nothing here posts or writes.

Already-built content (through 2027-01-31) is NOT rebuilt. The new rules (lived-moment questions, Fix #N in the
caption/card, loop end frame, PINNED COMMENT block, cast bible) apply to content BUILT from GO_LIVE on, which means:
  news  from 2026-12-20: built each morning by the 6 AM job, so the first new-format post is the first run after the
        6 AM routine prompt is replaced with prompts/6am-news-build-push.txt from ticket-closed-ops (David's step).
  meme, fix, reel from 2027-02-01: the first day that is not built yet (runway ends 2027-01-31).
Fix numbers are the exception: they are stored for every fix (tools/fix_numbers.py), shown only on new builds.
Baseline to compare against: Dec 15-18, 2026 (~240 views a slot, saves 0, shares 0, comments only on specific
prompts). Recorded in ticket-closed-ops DECISIONS-AND-OPEN-ITEMS.md.

  is_new(slot, "2027-02-03") -> True    the date gets the new format when it is built
"""
GO_LIVE = "2026-12-19"            # rules and tools in main
FIRST_NEW_DAY = {"news": "2026-12-20", "meme": "2027-02-01", "fix": "2027-02-01", "reel": "2027-02-01"}
BASELINE = ("2026-12-15", "2026-12-18")


def is_new(slot, iso):
    """True when a post for this slot and date (YYYY-MM-DD) is built in the new format."""
    return iso >= FIRST_NEW_DAY[slot]


if __name__ == "__main__":
    assert not is_new("meme", "2027-01-31") and is_new("meme", "2027-02-01") and is_new("news", "2026-12-20")
    print("golive", GO_LIVE, FIRST_NEW_DAY)
