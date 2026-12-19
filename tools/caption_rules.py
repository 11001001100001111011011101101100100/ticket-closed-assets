"""
Ticket Closed: the closing-question rule for every caption (all four slots). Version 1.0 (12/19/2026).
Python 3.8+ stdlib only. Imported by the data builders (noon_data, meme_data, manga_data, fix_data_new) and copied as
a flag-only brand check into tc-content-check 1.5 (ticket-closed-ops). Never rewrites a caption.

WHY: since the Dec 14 video cutover every slot gets ~240 views, but comments only came on questions about something
the viewer has lived through (Dec 16 news: 4 comments; the Task Manager meme: 3 comments on 35 views). Choice and
yes/no questions got nothing.

THE RULE (applies to content built in the new format, see golive.py):
  1. The closing question asks about a LIVED MOMENT or a NUMBER from the viewer's own experience:
     the longest wait, the worst one, the last time, how many, what happened, what they found.
  2. No preference or choice questions ("Which X do you prefer?", "A or B?", "Pick a color", "What's your go-to?").
  3. No yes/no questions ("Do you...?", "Is it...?", "Ever...?"): one word answers end the conversation.
  4. The question stays the last line before the hashtags (brand rule). Meme/Reel/Fix keep
     "<question> 👇 Follow for daily IT memes!" on that line; Daily News keeps the question, then
     "Follow for daily IT memes!", then the hashtags.

GOOD (lived moment or number)                          BAD (and why)
  What's the longest you've waited on a progress bar?   Restart the adapter or restart the PC? (choice)
  How many icons are on your desktop right now?         Taskbar in the middle or on the left? (preference)
  What's the worst "free" download you've cleaned off?  Do you fill out the IT survey after a ticket? (yes/no)
  What turned out to be behind your last surprise       What's your go-to fix? (preference, no moment)
    reboot?
  When did you last test a restore, and what broke?     Ever found an "activated" PC that wasn't? (yes/no)

  question_problems("Restart the adapter or restart the PC?")  -> ["choice question (A or B)"]
  closing_question(caption)  -> the last sentence that ends in "?" outside the hashtags, or ""
Flag only: a hit means "rewrite the question before building", never a reason to block a post.
"""
import re

WH = re.compile(r"^(what|what's|whats|how|when|where|who|who's|whose|why|which)\b", re.I)
YES_NO = re.compile(r"^(do|does|did|is|isn't|are|aren't|was|were|have|has|had|can|could|will|would|should|shall|am|"
                    r"ever|anyone|any|anybody|got)\b", re.I)
PREFER = re.compile(r"\b(prefer|preferred|favou?rite|go-to|pick (one|a|an|your)|team \w+ or|vote|choose|would you "
                    r"rather|better:)\b", re.I)
WHICH_OR = re.compile(r"\bwhich\b[^?]*\bor\b|\bwhich (one|do you|would you|is better|works better)\b", re.I)
OR_WORD = re.compile(r"\bor\b", re.I)

RULE_TEXT = ("Closing question = a lived moment or a number from the viewer's own experience (the longest, the worst, "
             "the last time, how many). No preference/choice questions (A or B, which do you prefer, your go-to) and "
             "no yes/no questions. It stays the last line before the hashtags.")
GOOD = ["What's the longest you've waited on a progress bar?", "How many icons are on your desktop right now?",
        "What's the worst \"free\" download you've cleaned off a PC?",
        "What turned out to be behind your last surprise reboot?"]
BAD = ["Restart the adapter or restart the PC?", "Taskbar in the middle or on the left?", "Which do you reach for?",
       "Do you fill out the IT survey after a ticket?", "What's your go-to fix?"]


def closing_question(caption):
    """Last sentence ending in '?' in the caption body (hashtags and the follow line removed)."""
    body = re.sub(r"#\w+", " ", caption or "")
    body = re.sub(r"\U0001F447", " ", body)
    qs = re.findall(r"[^.!?\n]*\?", body)
    return qs[-1].strip(" \"'") if qs else ""


def question_problems(q):
    """Reasons a closing question breaks the rule. Empty list = passes. Deterministic, so it misses some and
    flags a few good ones; a human (or the build job) decides."""
    q = (q or "").strip().strip("\"'")
    if not q:
        return ["no closing question"]
    out = []
    head = re.sub(r"^[^A-Za-z]+", "", q)
    wh = bool(WH.match(head))
    if PREFER.search(q) or WHICH_OR.search(q):
        out.append("preference question (prefer / favorite / go-to / which ... or)")
    elif OR_WORD.search(q) and (not wh or ":" in q or re.search(r",\s*or\b", q, re.I)):
        out.append("choice question (A or B)")
    if YES_NO.match(head):
        out.append("yes/no question (one-word answer)")
    return out


def require_ok(slot, iso, q):
    """Build-time gate for the data files: a NEW-format entry (golive.is_new) with a question that breaks the rule
    raises ValueError naming the date, so the build stops before anything is rendered. Older entries pass as built."""
    from golive import is_new
    if is_new(slot, iso):
        bad = question_problems(q)
        if bad:
            raise ValueError(f"{slot} {iso}: closing question breaks the lived-moment rule ({'; '.join(bad)}): {q!r}. "
                             f"Rule: {RULE_TEXT}")
    return q


def caption_question_problems(caption):
    return question_problems(closing_question(caption))


if __name__ == "__main__":
    for g in GOOD:
        assert question_problems(g) == [], (g, question_problems(g))
    for b in BAD:
        assert question_problems(b), b
    print("caption_rules ok", len(GOOD), "good,", len(BAD), "bad")
