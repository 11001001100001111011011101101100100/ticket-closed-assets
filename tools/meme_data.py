"""Memes + Reels for Dec 20 2026 to Jan 31 2027. One entry = one 12 PM photo meme AND one 8 PM Reel (same text).
Edit here, then run build_month_tree.py. Fields: date, header, l1/t1 (top box), l2/t2 (bottom box), c2 (orange|green),
hook (caption line 1), q (comment-bait question, also the Reel end card), title (Reel title), tags (optional override).
q (12/19/2026): from golive.FIRST_NEW_DAY on, a lived moment or a number from the viewer's own experience; no preference/
choice or yes/no questions (tools/caption_rules.py; M() raises on a new-format entry that breaks it)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from caption_rules import require_ok  # noqa: E402

TAGS = [
    "#ITSupport #HelpDesk #SysAdminLife #TechHumor #ITLife",
    "#ITSupport #TechSupport #TicketLife #TechHumor #SysAdminLife",
    "#HelpDesk #ITHumor #TechSupport #SysAdmin #ITLife",
    "#ITSupport #WindowsAdmin #TechHumor #HelpDesk #ITLife",
    "#ITLife #SysAdminLife #TechMemes #ITSupport #HelpDesk",
]


def M(date, header, l1, t1, l2, t2, hook, q, title, c2="orange", tags=None):
    require_ok("meme", date, q)
    return dict(date=date, header=header, l1=l1, t1=t1, l2=l2, t2=t2, c2=c2, hook=hook, q=q, title=title, tags=tags)


MEMES = [
    M("2026-12-20", "IT SUPPORT: FAMILY EDITION", "THE FAMILY", '"You work in computers, right?"', "IT",
      "I fix the ones with ticket numbers. But bring it over.", "Every holiday gathering, same question. 💻",
      "What's the first thing a relative asked you to fix?", "\"You work in computers, right?\""),
    M("2026-12-21", "IT SUPPORT: CHANGE FREEZE", "WHAT MANAGEMENT SAYS", '"Change freeze starts Friday."', "WHAT HAPPENS",
      "Every change request arrives Thursday.", "Freeze week, as told by the ticket queue. 🧊",
      "How many changes have you seen squeezed in right before a freeze?", "The change freeze rush"),
    M("2026-12-22", "IT SUPPORT: EMAIL EDITION", "THE USER", '"My inbox is full."', "IT",
      "It says 47,000 unread. We should talk.", "Inbox zero is a myth. 📬",
      "What's the biggest unread count you've ever seen?", "47,000 unread emails"),
    M("2026-12-23", "IT SUPPORT: FILE NAMING", "THE FILE", "Report_final.docx", "THE FOLDER",
      "Report_final_v2_USE_THIS_ONE.docx", "Version control, office edition. 📄",
      "What's the worst file name you've ever found?", "Final_final_v2", c2="green"),
    M("2026-12-24", "IT SUPPORT: ON CALL", "WHAT I WANTED", "Christmas Eve off.", "WHAT I GOT",
      '"The VPN is down. Merry Christmas."', "On call doesn't take holidays. 🎄",
      "What's your worst holiday on-call story?", "Merry Christmas, the VPN is down"),
    M("2026-12-25", "IT SUPPORT: CHRISTMAS DAY", "WHAT I WISH FOR", "No tickets today.", "WHAT I GET",
      '"Hey, the family Wi-Fi isn\'t working."', "Merry Christmas from the help desk. 🎁",
      "What was the first tech problem someone handed you today?", "Christmas tech support"),
    M("2026-12-26", "IT SUPPORT: AFTER THE HOLIDAYS", "WHAT I EXPECT", "An easy first day back.", "WHAT I GET",
      '"My password expired over the break."', "Back to work, back to resets. 🔑",
      "How many password resets did your first day back bring?", "First day back"),
    M("2026-12-27", "IT SUPPORT: POWER OPTIONS", "THE USER", '"It won\'t shut down."', "IT",
      "You closed the lid two weeks ago. That's sleep.", "Closing the lid is not a shutdown. 💤",
      "How long has your PC gone without a real restart?", "That's sleep, not shutdown", c2="green"),
    M("2026-12-28", "IT SUPPORT: ACCESS", "THE USER", '"I can\'t open this folder."', "IT",
      "Correct. It's not your folder.", "Permissions are working as designed. 🔒",
      "What's the funniest access request you've gotten?", "\"I can't open this folder\""),
    M("2026-12-29", "IT SUPPORT: SPEED TEST", "THE USER", '"The internet is slow."', "IT",
      "You're on a video call, a download, and 50 tabs.", "It's never just the internet. 🐌",
      "What was really eating your bandwidth last time?", "\"The internet is slow\""),
    M("2026-12-30", "IT SUPPORT: YEAR END", "WHAT WE SAID IN JANUARY", '"This year we\'ll document everything."', "WHAT HAPPENED",
      "A sticky note on the monitor.", "Documentation: a year in review. 📝",
      "Where does your team really keep its procedures?", "The year in documentation"),
    M("2026-12-31", "IT SUPPORT: NEW YEAR'S EVE", "THE GOAL", "Zero open tickets by midnight.", "THE RESULT",
      "Three. And one is a printer.", "Happy New Year from the queue. 🎆",
      "How many tickets are you taking into the new year?", "Zero tickets by midnight"),
    M("2027-01-01", "IT SUPPORT: NEW YEAR, NEW PASSWORD", "THE USER", '"My new password is Password2027."', "IT",
      "That's last year's password with a new number.", "Fresh start, same habits. 🔐",
      "What's the most predictable password change you've seen?", "New year, new password"),
    M("2027-01-02", "IT SUPPORT: DATE CHANGE", "THE FILE NAME", "Budget_2026_FINAL", "THE CALENDAR",
      "It's 2027. Please rename it.", "Every January, every file. 📅",
      "How many files still say 2026 on your desktop?", "Budget_2026_FINAL"),
    M("2027-01-03", "IT SUPPORT: REMOTE WORK", "THE USER", '"Can you hear me?"', "IT",
      "Your mic is muted. Again.", "The sentence of the decade. 🎤",
      "How many times have you said it this week?", "\"Can you hear me?\"", c2="green"),
    M("2027-01-04", "IT SUPPORT: FIRST MONDAY", "WHAT I EXPECT", "A calm first Monday back.", "WHAT I GET",
      '40 tickets that say "can\'t log in."', "Welcome back to the queue. ☕",
      "How big was your first-Monday ticket pile?", "The first Monday of the year"),
    M("2027-01-05", "IT SUPPORT: NEW PHONE", "THE USER", '"I got a new phone."', "IT",
      "Great. Your authenticator app didn't come with it.", "The MFA surprise. 📱",
      "How many MFA resets for a lost phone have you done this year?", "\"I got a new phone\""),
    M("2027-01-06", "IT SUPPORT: SCREEN SHARING", "THE USER", '"Can you see my screen?"', "IT",
      "Yes. Please close the banking tab.", "Share the window, not the whole desktop. 🖥️",
      "What's the most surprising thing you've seen on a shared screen?", "\"Can you see my screen?\""),
    M("2027-01-07", "IT SUPPORT: CLOUD STORAGE", "THE USER", '"Where did my file go?"', "IT",
      "Is it local, OneDrive, or the other OneDrive?", "Where files go to hide. ☁️",
      "How many places did you check before you found it?", "Where did my file go?"),
    M("2027-01-08", "IT SUPPORT: HARDWARE REFRESH", "THE USER", '"My laptop is old and slow."', "IT",
      "It's seven years old. It has earned a rest.", "Retirement planning for laptops. 💻",
      "What's the oldest laptop still in service near you?", "The seven-year-old laptop"),
    M("2027-01-09", "IT SUPPORT: ALERTS", "WHAT I WANTED", "To sleep in on Saturday.", "WHAT I GOT",
      "2:13 AM alert: disk space at 98%.", "The 2 AM alert club. 🚨",
      "What's the strangest alert that ever woke you up?", "The 2:13 AM alert"),
    M("2027-01-10", "IT SUPPORT: SCREENSHOTS", "THE USER", "Sends a phone photo of the screen.", "IT",
      "Thank you. I can read almost none of it.", "Please use Win+Shift+S. 📸",
      "What's the worst screenshot you've ever received?", "The phone photo of a screen"),
    M("2027-01-11", "IT SUPPORT: ACCOUNT LOCKOUT", "THE USER", '"I think I\'m locked out."', "IT",
      "You typed it wrong five times. Yes.", "Lockout threshold reached. 🔒",
      "How many tries is your lockout set to?", "\"I think I'm locked out\""),
    M("2027-01-12", "IT SUPPORT: PATCH TUESDAY", "WHAT I SAY", '"It\'s just a routine patch."', "WHAT I MEAN",
      "Please let it be a routine patch.", "Patch Tuesday, translated. 🩹",
      "What's the worst Patch Tuesday you've lived through?", "Patch Tuesday, translated", c2="green",
      tags="#ITSupport #PatchTuesday #SysAdminLife #TechHumor #HelpDesk"),
    M("2027-01-13", "IT SUPPORT: BLUE SCREEN", "THE USER", '"It fixed itself, so I didn\'t write down the error."', "IT",
      "It will happen again. At a worse time.", "The blue screen sequel. 💙",
      "What's the most memorable blue screen you've seen?", "The blue screen that fixed itself"),
    M("2027-01-14", "IT SUPPORT: SOFTWARE REQUESTS", "THE USER", '"I need this free tool installed."', "IT",
      "From which website? Please say a good one.", "Free download, expensive ticket. 🛑",
      "What's the worst \"free tool\" request you've received?", "The free tool request"),
    M("2027-01-15", "IT SUPPORT: DOCKING STATIONS", "THE USER", '"My monitors stopped working."', "IT",
      "Check the cable that fell behind the desk.", "It's usually the dock. 🔌",
      "How often is the dock the culprit?", "\"My monitors stopped working\""),
    M("2027-01-16", "IT SUPPORT: CAPS LOCK", "THE USER", '"My password doesn\'t work."', "IT",
      "Check Caps Lock. Trust me.", "Classic. Still undefeated. ⌨️",
      "How often does Caps Lock win?", "Check Caps Lock", c2="green"),
    M("2027-01-17", "IT SUPPORT: DISPLAY SETTINGS", "THE USER", '"My screen is too dark."', "IT",
      "That's the brightness slider. It's on the left.", "Settings, now with sliders. 🔆",
      "What's the dimmest screen a user has called in as broken?", "\"My screen is too dark\""),
    M("2027-01-18", "IT SUPPORT: MEETINGS", "THE USER", '"The meeting link doesn\'t work."', "IT",
      "That link was for last Tuesday.", "Check the date on the invite. 📆",
      "How many old meeting links have you reused by accident?", "The old meeting link"),
    M("2027-01-19", "IT SUPPORT: STORAGE", "THE USER", '"My storage is full."', "IT",
      "Why are there nine copies of the same video?", "Delete one. Please. 🎞️",
      "What's taking up the most space on your PC?", "Nine copies of one video"),
    M("2027-01-20", "IT SUPPORT: BLUETOOTH", "THE USER", '"My headphones won\'t connect."', "IT",
      "They're connected to your phone. In another room.", "Bluetooth, the great mystery. 🎧",
      "Where did your headphones last connect by mistake?", "\"My headphones won't connect\""),
    M("2027-01-21", "IT SUPPORT: RESTARTS", "THE POP-UP", '"Restart now or later?"', "THE USER",
      "Later. Again. For 41 days.", "Later is not a plan. 🔁",
      "What's the longest uptime you've seen on a user PC?", "Restart now or later?"),
    M("2027-01-22", "IT SUPPORT: ASSET TAGS", "THE USER", '"It\'s the laptop on the left."', "IT",
      "There are 40 laptops on the left.", "Asset tags exist for a reason. 🏷️",
      "How long did it take to find the last missing laptop?", "The laptop on the left"),
    M("2027-01-23", "IT SUPPORT: AUTOMATION", "WHAT I SAID", '"I\'ll automate it in 20 minutes."', "WHAT HAPPENED",
      "Six hours, and a much better script.", "Worth it, mostly. ⚙️",
      "What's the longest you've spent automating a 2-minute task?", "Automating a 2-minute task", c2="green",
      tags="#ITSupport #PowerShell #SysAdminLife #TechHumor #ITLife"),
    M("2027-01-24", "IT SUPPORT: POWER", "THE OFFICE", '"We need more outlets."', "IT",
      "That's a power strip plugged into a power strip.", "Please stop daisy-chaining. ⚡",
      "What's the most chained power setup you've seen?", "Power strip plugged into a power strip"),
    M("2027-01-25", "IT SUPPORT: SYNC", "THE USER", '"Everything I saved is gone."', "IT",
      "Quick question: is it syncing?", "Check the sync icon first. 🔄",
      "What's the saddest \"it didn't sync\" story you know?", "\"Everything I saved is gone\""),
    M("2027-01-26", "IT SUPPORT: MEETINGS, PART 2", "THE MEETING", '"This could have been an email."', "THE EMAIL",
      "This could have been a ticket.", "The chain of efficiency. 📧",
      "What's the last meeting that should have been an email?", "Meeting, email, ticket", c2="green"),
    M("2027-01-27", "IT SUPPORT: PASSWORD LENGTH", "THE USER", '"Why does my password need to be this long?"', "IT",
      'Because "letmein1" lasted four minutes.', "Length beats cleverness. 🔑",
      "What's the worst password you've seen written on a sticky note?", "Why so many characters?"),
    M("2027-01-28", "IT SUPPORT: DATA PRIVACY DAY", "THE USER", '"I\'ll just share my whole screen."', "IT",
      "Please close the salary spreadsheet first.", "Happy Data Privacy Day. 🔒",
      "What's on your screen you'd rather not share?", "Share the window, not the desktop",
      tags="#ITSupport #DataPrivacyDay #SysAdminLife #TechHumor #HelpDesk"),
    M("2027-01-29", "IT SUPPORT: SHUTDOWN", "THE USER", '"I held the power button and it worked."', "IT",
      "It worked. Your unsaved document did not.", "Hold with care. 🔘",
      "What did you lose to a forced shutdown?", "The forced shutdown"),
    M("2027-01-30", "IT SUPPORT: DUPLICATE TICKETS", "THE USER", "Submits the same ticket five times.", "THE QUEUE",
      "Now we have five tickets and one problem.", "One issue, five tickets. 🎫",
      "What's your record for duplicate tickets on one issue?", "Five tickets, one problem"),
    M("2027-01-31", "IT SUPPORT: MONTH END", "WHAT I SAID", '"January was quiet."', "WHAT I MEAN",
      "I haven't looked at the ticket count yet.", "Let's not check the dashboard. 📊",
      "How many tickets did you close in January?", "\"January was quiet\"", c2="green"),
]


def fb_caption(m, i):
    tags = m["tags"] or TAGS[i % len(TAGS)]
    return f"{m['hook']}\n\n{m['q']} 👇 Follow for daily IT memes!\n\n{tags}"


if __name__ == "__main__":
    import datetime
    assert len(MEMES) == 43, len(MEMES)
    d0 = datetime.date(2026, 12, 20)
    for k, m in enumerate(MEMES):
        assert m["date"] == (d0 + datetime.timedelta(days=k)).isoformat(), (k, m["date"])
        assert max(len(m["t1"]), len(m["t2"])) < 85, m["date"]
    print("memes ok", len(MEMES))
