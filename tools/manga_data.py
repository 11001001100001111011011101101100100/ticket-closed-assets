"""Manga "USER vs. IT" scripts: one entry per day = 12 PM meme AND 8 PM Reel (same scene). Dec 4 2026 to Jan 31 2027.
Fields: date, customer (brenda|chad|gloria|sam|tyler|pat), user (speech bubble), thought (David's thought bubble),
res (resolution, printed after "Ticket closed. "), sfx (corner text, optional), clock ((h, m), optional),
stamp (small text in the TICKET CLOSED stamp). title and q (Reel end-card question) come from meme_data.py for Dec 20 on.
Captions are NOT here: they stay in each day's _meme.txt / _reel.txt (unchanged from the original schedule).
q (12/19/2026): from golive.FIRST_NEW_DAY["reel"] on, a lived moment or a number from the viewer's own experience; no
preference/choice or yes/no questions (tools/caption_rules.py; _fill() raises on a new-format entry that breaks it).
customer (12/19/2026): from golive.FIRST_NEW_DAY["reel"] on, the customer comes from tools/cast_bible.py by ticket
type: write customer="auto" (resolved from title + user + thought) or the same key cast_bible.pick() gives; any
other key raises in _fill()."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from caption_rules import require_ok  # noqa: E402


def E(date, customer, user, thought, res, sfx=None, clock=None, stamp="RESOLVED", title=None, q=None):
    return dict(date=date, customer=customer, user=user, thought=thought, res=res, sfx=sfx, clock=clock, stamp=stamp, title=title, q=q)


_RAW = [
    E("2026-12-04", "sam", "Hey, QUICK question! It'll only take a sec!",
      "Translation: the VPN, the printer, a password reset... and \"oh, one more thing.\"",
      "(Resolution: 5:00 PM was a myth.)", "4:58 PM", (4, 58), "7:42 PM",
      'The 4:58 PM "quick question"', "What's your 4:58 PM ticket story?"),
    E("2026-12-05", "chad", "Let's push the update now. It's Friday, everyone's here!",
      "Translation: my weekend is now a bridge call with 40 people.",
      "(Resolution: rolled back. Weekend not recovered.)", "4:45 PM", (4, 45), "SUNDAY 11 PM",
      "The Friday 4:45 PM outage", "What's your worst Friday afternoon IT moment?"),
    E("2026-12-06", "tyler", "My laptop is slow. I only have a few tabs open.",
      "Task Manager says 147 tabs and 14 GB of RAM. \"A few.\"",
      "(Resolution: tabs closed. The laptop can breathe.)", "14 GB RAM", None, "RAM FREED",
      "Chrome vs. 14 GB of RAM", "How much RAM is your browser using right now?"),
    E("2026-12-07", "gloria", "This has been broken since the day I started!",
      "It's on the known issues list. Page one. Since 2019.",
      "(Resolution: still a known issue. Now with a ticket number.)", "SINCE 2019", None, "KNOWN ISSUE",
      '"It\'s a known issue"', "What's an IT \"known issue\" you've lived with forever?"),
    E("2026-12-08", "brenda", "It says \"Working on updates, 30%.\" I have a meeting!",
      "It's Patch Tuesday. It said 30% an hour ago. It will say 30% for another hour.",
      "(Resolution: update finished. Meeting started late.)", "30%", None, "UPDATED",
      "Patch Tuesday, stuck at 30%", "How long has your PC sat at 30% on Patch Tuesday?"),
    E("2026-12-09", "brenda", "Is there a guide for this anywhere?",
      "It's pinned in the team chat, linked in the email, and taped to your monitor.",
      "(Resolution: sent the link. Again.)", "PAGE 1", None, "LINK SENT",
      "Documentation nobody reads", "Do you write documentation nobody reads?"),
    E("2026-12-10", "chad", "I've fought this all morning. It's CRITICAL!",
      "It needs one restart. I'll call it \"re-initializing the session.\"",
      "(Resolution: session re-initialized. Took 30 seconds.)", "URGENT!!", None, "0:30",
      "The 30-second fix", "What's the simplest fix you've ever dressed up as a pro move?"),
    E("2026-12-11", "tyler", "I didn't click anything, I swear!",
      "The logs say you clicked it. Twice. Then hit \"Allow.\"",
      "(Resolution: the logs never lie.)", "*CLICK*", None, "PER THE LOGS",
      '"I didn\'t click anything"', "What's the most-denied thing you've found in the logs?"),
    E("2026-12-12", "gloria", "Can you look at mine first? It's quick.",
      "Translation: cut in front of 63 tickets. All of them \"quick.\"",
      "(Resolution: first in, first out. Mostly.)", "QUEUE: 63", None, "IN ORDER",
      '"I\'ll fix it right away"', "How long is your ticket queue today?"),
    E("2026-12-13", "chad", "Can we just reboot that old server in the closet?",
      "Nobody knows what it does. It has 2,914 days of uptime. We do not touch it.",
      "(Resolution: server left alone. Server is happy.)", "BEEP... BEEP", None, "DON'T TOUCH",
      "The ancient server nobody touches", "What's the oldest thing still running in your office?"),
    E("2026-12-14", "brenda", "My monitor is broken. The screen is totally black!",
      "The power light is off. It's the button. It's always the button.",
      "(Resolution: pressed the power button.)", "CLICK?", None, "POWER ON",
      'The "broken" monitor', "What's your best \"it wasn't plugged in\" story?"),
    E("2026-12-15", "sam", "Ticket: \"It's not working. Fix ASAP.\"",
      "What isn't? Where? Since when? ...Guess I'll start with everything.",
      "(Resolution: details requested. Twice.)", "PRIORITY: HIGH", None, "DETAILS?",
      "The least helpful ticket ever", "What's the most useless ticket description you've ever seen?"),
    E("2026-12-16", "tyler", "It showed some error. I closed it.",
      "No code, no screenshot. Time to open Event Viewer and play detective.",
      "(Resolution: found it in the logs. Elementary.)", "ERROR?", None, "SOLVED",
      "IT detective work", "What's your favorite error message of all time?"),
    E("2026-12-17", "gloria", "The update said 10 minutes. It's been an hour!",
      "Update minutes are like dog years. \"10 minutes\" means \"sometime today.\"",
      "(Resolution: update finished. Eventually.)", "47%...", (11, 10), "100%",
      '"This will take 10 minutes"', "What's the longest update you've ever waited through?"),
    E("2026-12-18", "brenda", "I can't find my file. It's on my desktop somewhere.",
      "There are 412 icons on that desktop. Folders exist. Please.",
      "(Resolution: file found. Folders created.)", "412 ICONS", None, "FOUND IT",
      "Everything on the desktop", "Where do you actually save your files?"),
    E("2026-12-19", "chad", "Don't worry, everything is backed up.",
      "When was the last restore test? ...So nobody has ever tested it.",
      "(Resolution: restore tested. It works. Phew.)", "BACKUP: ???", None, "RESTORED",
      '"Everything is backed up"', "When did you last test your backups?"),
    E("2026-12-20", "pat", "You work in computers, right? Can you look at my printer?",
      "Holiday help desk is now open. Payment accepted in pie.",
      "(Resolution: printer fixed. Extra pie earned.)", "HO HO HO", None, "PIE PAID"),
    E("2026-12-21", "chad", "The change freeze starts Friday. Can we sneak in a few?",
      "Translation: 26 change requests, all due Thursday at 4 PM.",
      "(Resolution: frozen. Mostly.)", "FREEZE!", None, "FROZEN"),
    E("2026-12-22", "gloria", "My inbox is full. Can you make it bigger?",
      "47,000 unread, Gloria. The inbox isn't too small.",
      "(Resolution: archive rule set. The inbox can breathe.)", "47,000 UNREAD", None, "INBOX 0"),
    E("2026-12-23", "brenda", "Which one of these is the final report?",
      "Report_final_v2_USE_THIS_ONE (3).docx. None of them. All of them.",
      "(Resolution: version history turned on.)", "FINAL?", None, "V1 ONLY"),
    E("2026-12-24", "sam", "The VPN is down! Merry Christmas!",
      "Translation: my Christmas Eve is now a remote session.",
      "(Resolution: VPN up. Cocoa cold.)", "CHRISTMAS EVE", (7, 30), "9:12 PM"),
    E("2026-12-25", "tyler", "Hey, the family Wi-Fi isn't working!",
      "Twenty new gadgets on one old router. Merry Christmas to the router.",
      "(Resolution: router restarted. Holiday saved.)", "DING DONG", None, "MERRY XMAS"),
    E("2026-12-26", "brenda", "My password expired over the break!",
      "Translation: reset number one of thirty-seven today. Coffee, please.",
      "(Resolution: reset done. 36 to go.)", "RESET #1", None, "1 OF 37"),
    E("2026-12-27", "chad", "It won't shut down. It's been on for weeks!",
      "Chad, you close the lid. That's sleep, not shutdown.",
      "(Resolution: a real restart. Everything works.)", "UPTIME: 14 DAYS", None, "RESTARTED"),
    E("2026-12-28", "tyler", "I can't open this folder!",
      "Correct. It's HR's folder. Permissions are working perfectly.",
      "(Resolution: working as designed.)", "ACCESS DENIED", None, "AS DESIGNED"),
    E("2026-12-29", "sam", "The internet is so slow today!",
      "A video call, a 40 GB download and 50 tabs. The internet is fine.",
      "(Resolution: download paused. Internet \"fixed.\")", "BUFFERING...", None, "FAST AGAIN"),
    E("2026-12-30", "gloria", "This year, we document everything.",
      "Last year's documentation: one sticky note. It says \"ask David.\"",
      "(Resolution: the sticky note became a wiki page.)", "NEW YEAR, NEW DOCS", None, "DOCUMENTED"),
    E("2026-12-31", "chad", "Let's get to zero tickets by midnight!",
      "Three left. One is a printer. The printer will win.",
      "(Resolution: two closed. The printer carries over.)", "11:59 PM", (11, 59), "12:00 AM"),
    E("2027-01-01", "sam", "My new password is Password2027. Secure, right?",
      "Same password, new number. Hackers love a fresh start too.",
      "(Resolution: passphrase set. MFA on.)", "2027!", None, "SECURED"),
    E("2027-01-02", "brenda", "Where's the budget file? The one that says FINAL?",
      "Budget_2026_FINAL. It's 2027, Brenda. Please rename it.",
      "(Resolution: file renamed. Year updated.)", "JAN 2", None, "RENAMED"),
    E("2027-01-03", "tyler", "Can you hear me? Hello? Can you hear me?",
      "Your mic is muted. Again. The red one. Bottom left.",
      "(Resolution: unmuted.)", "*SILENCE*", None, "UNMUTED"),
    E("2027-01-04", "gloria", "Nobody can log in! It's the first Monday!",
      "Forty tickets, one cause: every password was forgotten over the break.",
      "(Resolution: 40 resets. One coffee.)", "MONDAY 8 AM", (8, 0), "40 RESETS"),
    E("2027-01-05", "chad", "I got a new phone. Now I can't sign in!",
      "The authenticator app stayed on the old phone. Which you factory reset.",
      "(Resolution: MFA registered again.)", "MFA?!", None, "MFA FIXED"),
    E("2027-01-06", "sam", "Can you see my screen?",
      "Yes. Also your banking tab and 14 shopping carts. Share the window.",
      "(Resolution: window shared. Tabs closed.)", "SHARING...", None, "PRIVATE"),
    E("2027-01-07", "brenda", "Where did my file go?!",
      "Local, OneDrive, or the other OneDrive? Let the search begin.",
      "(Resolution: found. It was in Downloads.)", "FILE NOT FOUND", None, "FOUND IT"),
    E("2027-01-08", "tyler", "My laptop is soooo slow!",
      "It's seven years old. It has earned retirement. With honors.",
      "(Resolution: replacement ordered. Old laptop retired.)", "BOOTING...", None, "RETIRED"),
    E("2027-01-09", "gloria", "Did you see the alert from last night?",
      "2:13 AM. Disk at 98%. I saw it. In my sleep. Twice.",
      "(Resolution: disk cleaned. Sleep not recovered.)", "2:13 AM", (2, 13), "DISK 41%"),
    E("2027-01-10", "sam", "I sent you a screenshot of the error!",
      "A blurry phone photo of the screen. I can read the word \"error.\"",
      "(Resolution: taught Win+Shift+S.)", "*SNAP*", None, "WIN+SHIFT+S"),
    E("2027-01-11", "brenda", "I think I'm locked out!",
      "Five wrong tries in 30 seconds. Yes, Brenda. Very locked.",
      "(Resolution: unlocked. Caps Lock off.)", "LOCKED", None, "UNLOCKED"),
    E("2027-01-12", "chad", "Is tonight's patch going to be a problem?",
      "\"It's routine.\" Translation: please, PLEASE let it be routine.",
      "(Resolution: patched. Nothing broke. Yet.)", "PATCH TUESDAY", None, "PATCHED"),
    E("2027-01-13", "tyler", "It blue-screened, but it fixed itself!",
      "No error code written down. It will be back. At a worse time.",
      "(Resolution: dump file read. Driver updated.)", "BLUE SCREEN", None, "DRIVER FIXED"),
    E("2027-01-14", "sam", "Can you install this free tool for me?",
      "From which website? Please say a good one... it's not a good one.",
      "(Resolution: the approved tool was installed instead.)", "FREE!!!", None, "APPROVED"),
    E("2027-01-15", "gloria", "Both of my monitors stopped working!",
      "The dock cable fell behind the desk. It's always the dock.",
      "(Resolution: cable plugged back in.)", "NO SIGNAL", None, "DOCKED"),
    E("2027-01-16", "brenda", "My password doesn't work anymore!",
      "Caps Lock is on. The undefeated champion of the help desk.",
      "(Resolution: Caps Lock off.)", "CAPS LOCK", None, "caps off"),
    E("2027-01-17", "chad", "My screen is way too dark. Is it broken?",
      "That's the brightness slider, Chad. It's set to 1%.",
      "(Resolution: brightness at 80%. Eyes saved.)", "1%", None, "80%"),
    E("2027-01-18", "sam", "The meeting link doesn't work!",
      "That invite was for last Tuesday. The meeting is over, Sam.",
      "(Resolution: a new link was sent.)", "LAST TUESDAY", None, "NEW LINK"),
    E("2027-01-19", "tyler", "My storage is full again!",
      "Nine copies of the same 4 GB video. In three folders. Why.",
      "(Resolution: eight copies deleted.)", "DISK FULL", None, "36 GB FREE"),
    E("2027-01-20", "gloria", "My headphones won't connect!",
      "They're connected to your phone. In your car. In the parking lot.",
      "(Resolution: paired again. Phone stays in the car.)", "PAIRING...", None, "PAIRED"),
    E("2027-01-21", "chad", "Restart now or later? Later, obviously.",
      "He's clicked \"later\" for 41 days. The update is getting impatient.",
      "(Resolution: restarted. Finally.)", "UPTIME: 41 DAYS", None, "RESTARTED"),
    E("2027-01-22", "brenda", "It's the laptop on the left. You can't miss it.",
      "There are 40 laptops on the left. All gray. Asset tag, please.",
      "(Resolution: asset tag found. Laptop fixed.)", "WHICH ONE?", None, "TAG FOUND"),
    E("2027-01-23", "gloria", "Can you automate this 2-minute task?",
      "Sure, 20 minutes. (Six hours later.) A beautiful PowerShell script.",
      "(Resolution: automated. Six hours well spent.)", "2 MINUTES", None, "AUTOMATED"),
    E("2027-01-24", "sam", "We need more outlets over here!",
      "That's a power strip plugged into a power strip plugged into a power strip.",
      "(Resolution: one proper power strip installed.)", "ZAP!", None, "SAFE NOW"),
    E("2027-01-25", "tyler", "Everything I saved is gone!",
      "Quick question first: is that little sync icon still spinning?",
      "(Resolution: sync finished. Files are back.)", "SYNCING...", None, "SYNCED"),
    E("2027-01-26", "chad", "This meeting could have been an email.",
      "And your email could have been a ticket. With details.",
      "(Resolution: ticket submitted. Finally.)", "MEETING #6", None, "TICKETED"),
    E("2027-01-27", "brenda", "Why does my password need to be so long?",
      "Because \"letmein1\" lasted four minutes. Try a passphrase.",
      "(Resolution: passphrase set.)", "16+ CHARACTERS", None, "STRONG"),
    E("2027-01-28", "gloria", "I'll just share my whole screen.",
      "Please close the salary spreadsheet first. Please.",
      "(Resolution: window shared. Privacy kept.)", "SHARING...", None, "PRIVATE"),
    E("2027-01-29", "sam", "I held the power button and it worked!",
      "It worked. Your unsaved document did not.",
      "(Resolution: AutoRecover found most of it.)", "*CLICK*", None, "RECOVERED"),
    E("2027-01-30", "tyler", "I sent the ticket five times so you'd see it!",
      "Now we have five tickets and one problem. I saw the first one.",
      "(Resolution: merged. One ticket. One fix.)", "x5", None, "MERGED"),
    E("2027-01-31", "chad", "January was quiet, right?",
      "I haven't checked the ticket count. I'm not going to.",
      "(Resolution: dashboard left closed.)", "JAN 31", None, "DON'T LOOK"),
    E("2027-02-01", "auto", "Can I get admin rights? I just need to install one thing.",
      "Translation: a free PDF tool, three toolbars, and something that mines crypto.",
      "(Resolution: request denied. IT installed the approved tool.)", "ADMIN?!", None, "DENIED",
      "Admin rights, please?", "What's the funniest reason someone asked you for admin rights?"),
]


def _cast(e):
    """12/19/2026: new-format Reels take the customer from the cast bible by ticket type."""
    from golive import is_new
    import cast_bible as cb
    if e["customer"] == "auto" or is_new("reel", e["date"]):
        want = cb.pick(" ".join(x for x in (e.get("title"), e["user"], e["thought"]) if x))
        if e["customer"] == "auto":
            e["customer"] = want
        elif e["customer"] != want:
            raise ValueError(f"reel {e['date']}: customer {e['customer']!r}, but the cast bible gives {want!r} for "
                             f"this ticket type (use customer=\"auto\")")


def _fill():
    from meme_data import MEMES
    by = {m["date"]: m for m in MEMES}
    out = []
    for e in _RAW:
        if e["date"] in by:
            e["title"] = e["title"] or by[e["date"]]["title"]
            e["q"] = e["q"] or by[e["date"]]["q"]
        e["stamp"] = e["stamp"].upper()
        assert e["title"] and e["q"], e["date"]
        require_ok("reel", e["date"], e["q"])
        _cast(e)
        assert len(e["user"]) <= 75 and len(e["thought"]) <= 95, (e["date"], len(e["user"]), len(e["thought"]))
        out.append(e)
    return out


ENTRIES = _fill()

if __name__ == "__main__":
    import datetime
    d0 = datetime.date(2026, 12, 4)
    for k, e in enumerate(ENTRIES):
        assert e["date"] == (d0 + datetime.timedelta(days=k)).isoformat(), e["date"]
    print("ok", len(ENTRIES), ENTRIES[0]["date"], ENTRIES[-1]["date"])
