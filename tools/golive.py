"""
Ticket Closed: go-live dates for the engagement changes (David approved all five at once on 12/18/2026).
Version 1.2 (12/19/2026; 1.1 12/18/2026; 1.0 12/19/2026 UTC). Python 3.8+ stdlib only. Imported by the builders; nothing here posts or writes.

1.1: David asked (12/18/2026 10:09 PM ET) to rebuild the already-built days in the new format instead of waiting for
Feb 1. Meme, fix and reel from 2026-12-19 through 2027-01-31 were rebuilt that night (cards, videos, Reel covers,
captions with lived-moment questions, Fix #N, PINNED COMMENT blocks, cast bible customers). Everything built from
these dates on uses the new rules:
  news  from 2026-12-19: built each morning by the 6 AM job, so the first new-format post is the first run after the
        6 AM routine prompt is replaced with prompts/6am-news-build-push.txt from ticket-closed-ops (David's step).
  meme, fix, reel from 2026-12-19.
Fix numbers are stored for every fix (tools/fix_numbers.py) and shown from 2026-12-19 (Fix #28).
Baseline to compare against: Dec 15-18, 2026 (~240 views a slot, saves 0, shares 0, comments only on specific
prompts). Recorded in ticket-closed-ops DECISIONS-AND-OPEN-ITEMS.md.

1.2 (12/19/2026): Daily News caption ORDER (caption_rules.news_caption_problems): hook first, satire line moved to
just before the hashtags. Target first day 2026-12-20, the first 6 AM build after David swaps the routine prompt to
prompts/6am-news-build-push.txt (ticket-closed-ops). Already-built news (Dec 19 and earlier) keeps its order.

  is_new(slot, "2026-12-20") -> True    the date gets the new format when it is built
"""
GO_LIVE = "2026-12-19"            # rules and tools in main
FIRST_NEW_DAY = {"news": "2026-12-19", "meme": "2026-12-19", "fix": "2026-12-19", "reel": "2026-12-19"}
BASELINE = ("2026-12-15", "2026-12-18")
NEWS_ORDER_FIRST_DAY = "2026-12-20"   # 1.2: hook-first news captions; satire line before the hashtags


def is_new(slot, iso):
    """True when a post for this slot and date (YYYY-MM-DD) is built in the new format."""
    return iso >= FIRST_NEW_DAY[slot]


if __name__ == "__main__":
    assert not is_new("meme", "2026-12-18") and is_new("meme", "2026-12-19") and is_new("news", "2026-12-19")
    print("golive", GO_LIVE, FIRST_NEW_DAY, "news caption order from", NEWS_ORDER_FIRST_DAY)
