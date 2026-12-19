"""
Ticket Closed: the closing-question rule for every caption (all four slots) and the Daily News caption order.
Version 1.2 (12/19/2026; 1.1, 1.0 12/19/2026).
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
     "<question> 👇 Follow for daily IT memes!" on that line. Daily News keeps the question, then
     "Follow for daily IT memes!", then (from golive.NEWS_ORDER_FIRST_DAY) the satire line, then the hashtags.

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

1.1 DAILY NEWS CAPTION ORDER (David's decision 12/19/2026; order only, no format, schedule or tone change). From
golive.NEWS_ORDER_FIRST_DAY the FB and IG news captions run, one part per paragraph:
  1. Hook: one line, the consequence or joke in David's deadpan voice, aimed at the vendor or the situation, never at
     the affected users, and backed by the same facts as the body (no exaggeration).
  2. "<NAME> vs. DAVID." + the facts (unchanged).
  3. David: "..." Ticket closed. (unchanged)
  4. The lived-moment question, then "Follow for daily IT memes!" (unchanged).
  5. "Satire from Ticket Closed: Daily News." on its own line (moved here from the start; still in every news caption).
  6. Hashtags (unchanged).
  news_caption_problems(caption) -> [] when the order holds. It cannot judge the hook's tone or facts: the build job does.
  python3 -I tools/caption_rules.py news <file with one caption>      prints OK or the problems
1.2 NEWS HASHTAGS (David, 12/19/2026): #Satire replaces #TechHumor in news captions and sits early in the hashtag line
(first four tags, before any platform truncation). The tag count stays the same (a swap, not an addition); #ITLife stays.
An FB caption that never had #TechHumor drops its last, least relevant tag to make room. #TechTok is added later by
tiktok_news_row.py, unchanged.
The on-image satire marks (card footer "Satire. Follow for daily IT news!") are not touched by this rule.
"""
import re
import sys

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


NEWS_DISCLOSURE = "Satire from Ticket Closed: Daily News."
NEWS_FOLLOW = "Follow for daily IT memes!"
VS_LINE = re.compile(r"\b[A-Z][A-Z]+ vs\. DAVID\.")
TXT_LABEL = re.compile(r"^[A-Z][A-Z /]{2,40}:")   # TicketPost's txt block marker: a caption line like this cuts it


def news_caption_problems(caption):
    """Reasons a Daily News caption breaks the 1.1 order (hook, cast + facts, David + Ticket closed., question,
    follow line, satire line, hashtags). Empty list = passes."""
    lines = [ln.strip() for ln in (caption or "").strip().splitlines() if ln.strip()]
    if not lines:
        return ["empty caption"]
    out = []
    tag = next((i for i, ln in enumerate(lines) if ln.startswith("#")), None)
    body = lines[:tag] if tag is not None else lines
    if tag is None:
        out.append("no hashtag line")
    n = sum(ln.count(NEWS_DISCLOSURE) for ln in lines)
    if n == 0:
        out.append(f'satire line missing: "{NEWS_DISCLOSURE}" must be in every news caption')
    elif n > 1:
        out.append("satire line appears more than once")
    if lines[0].startswith("Satire from"):
        out.append("caption starts with the satire line: the hook goes first and the satire line moves to the end")
    elif VS_LINE.search(lines[0]) or lines[0].startswith("David:"):
        out.append('first line is not a hook: start with one deadpan line, then "<NAME> vs. DAVID." and the facts')
    if any(TXT_LABEL.match(ln) for ln in lines):
        out.append('a line starts with a capitals label and a colon (like "BREAKING:"): TicketPost reads that as the '
                   "end of the caption block, so reword it")
    tags = re.findall(r"#\w+", lines[tag]) if tag is not None else []
    if tag is not None:
        if "#TechHumor" in tags:
            out.append("#TechHumor must be swapped for #Satire in news captions")
        if "#Satire" not in tags:
            out.append("#Satire missing from the hashtags")
        elif tags.index("#Satire") > 3:
            out.append("#Satire must be one of the first four hashtags (before platform truncation)")
    if n == 1 and body and body[-1] != NEWS_DISCLOSURE:
        out.append("satire line must be its own line, right before the hashtags")
    vs = next((i for i, ln in enumerate(body) if VS_LINE.search(ln)), None)
    if vs is None:
        out.append('no "<NAME> vs. DAVID." cast line')
    fol = next((i for i, ln in enumerate(body) if ln == NEWS_FOLLOW), None)
    if fol is None:
        out.append(f'"{NEWS_FOLLOW}" missing as its own line')
    q = closing_question(caption)
    qi = next((i for i, ln in enumerate(body) if q and q in ln), None)
    tc = next((i for i, ln in enumerate(body) if "Ticket closed." in ln), None)
    if tc is None:
        out.append('"Ticket closed." missing')
    if q == "":
        out.append("no closing question")
    if None not in (vs, tc) and tc < vs:
        out.append('"Ticket closed." comes before the cast line')
    if None not in (tc, qi) and qi < tc:
        out.append('the question comes before "Ticket closed."')
    if None not in (qi, fol) and fol != qi + 1:
        out.append(f'"{NEWS_FOLLOW}" must be the line right after the question')
    return out


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "news":
        found = news_caption_problems(open(sys.argv[2], encoding="utf-8").read())
        print("OK" if not found else "\n".join(found))
        sys.exit(1 if found else 0)
    for g in GOOD:
        assert question_problems(g) == [], (g, question_problems(g))
    for b in BAD:
        assert question_problems(b), b
    print("caption_rules ok", len(GOOD), "good,", len(BAD), "bad")
