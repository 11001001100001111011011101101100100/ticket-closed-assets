"""
Ticket Closed: the recurring cast bible (engagement item 5). Version 1.0 (12/19/2026). Python 3.8+ stdlib only.
ONE file for the cast. The 8 PM Reel (manga_data.py / manga_factory.py) and the 6 AM Daily News (6 AM job, through
`python tools/cast_bible.py pick "<headline> <sub>"`) take the customer from here by ticket type, so the same person
always brings the same kind of ticket. David is the constant. Meme and Fix of the Day stay character-light (no change).

Rules (unchanged house rules, repeated here so a builder needs only this file):
  - Fictional people only. No real people, no brand logos, original jokes only.
  - David always calls the customer by name ("Brenda, ..."), never "Sir" or "Ma'am".
  - No pronouns for the customers in captions or bubbles: use the name.
  - The caption names the pairing the same way every time: "BRENDA vs. DAVID" (vs_line), the same words as the card
    header. Reel captions from the new format start "BRENDA vs. DAVID: <hook>" (caption_first_line); Daily News
    captions open the paragraph after the hook line with "SAM vs. DAVID." (from 2026-12-20; before that it came right
    after "Satire from Ticket Closed: Daily News.", which now sits before the hashtags, see caption_rules 1.1).
  - Dr. Pat Reboot (white lab coat, the pat_character art) is the fake expert quoted in the News card, not a customer.
    Pat appears as a customer only in content built before the new format; new Reels and News do not use Pat.

Character art: <key>_character.png (white background) in the Ticket Closed Claude project Library; David's is
tools/david_character.png. Visual notes below describe that art so a new panel matches it.

Voice (owner, Dec 30 2026): how each character sounds and how their card line is written, printed next to the look.
Canon: characters/README.md "Voices & card tones" and tools/EPISODE-PRODUCTION.md "THE TWO TONES"; change those first.

Daily News casting (owner, Dec 30 2026; characters/README.md "Daily News casting"), builds from Jan 1 2027 ET:
Chad and David anchor. Chad is the default; Brenda, Tyler, Gloria or Sam take the customer panel only when the
story is literally their ticket type (news_pick()). The 8 PM Reel still uses pick(), unchanged.

  python tools/cast_bible.py                     print the cast
  python tools/cast_bible.py pick "<headline> <sub>"       Daily News command (6 AM job): news_pick() from
                                                           Jan 1 2027 ET, pick() before that
  python tools/cast_bible.py news-pick "<headline> <sub>"  news_pick() on any date (for checking)
New-format Reel entries (golive.is_new) must use pick(); manga_data.py refuses a Reel customer that does not match.
"""
import datetime
import re
import sys

DAVID = dict(key="david", name="David", trait="The help desk tech. Deadpan, patient, seen every ticket twice.",
             visual="Brown swept hair, black rectangular glasses, full beard, lavender shirt, dark green tie.",
             voice="Flat, low, weary; never shouts. The deadpan closer — one short verdict line, dry, ends the joke.")

# Order matters only for ties: the first customer listed wins.
CUSTOMERS = [
    dict(key="brenda", name="Brenda", trait="Locked out again, sure the password is right.",
         visual="Silver-gray bob, black glasses, pearl earrings, light blue cardigan.",
         voice="Certain she is right and the system is wrong. Slightly indignant, polite edge.",
         tickets="passwords, sign-in, lockouts, MFA codes and prompts, Caps Lock, PINs, account access, recovery keys",
         words="password passwords passcode pin sign-in signin sign login log-in locked lockout lockouts mfa 2fa "
               "authenticator code codes otp caps account accounts credential credentials reset expired expire "
               "bitlocker recovery key keys identity okta entra sso"),
    dict(key="chad", name="Chad", trait="Wants it done now, on a Friday, without the change ticket.",
         visual="Chad Shaver: glasses, short dark hair, gray-white goatee, bright blue shirt, navy striped tie, red scarf.",
         voice="Bright, animated, confident at the start; rises sure → worried → terrified. The overconfident "
               "setup — wants it done now, certain it'll be fine.",
         tickets="risky changes, Friday deploys, outages, security shortcuts (turn off the antivirus, admin rights, "
                 "approving the 3 AM prompt), phishing, shadow IT, cloud moves, backups that supposedly exist",
         words="change changes deploy deployment rollout friday freeze outage outages down incident server servers "
               "antivirus defender firewall admin rights phishing phish scam usb security breach patch rollback "
               "cloud migrate migration backup backups restore snapshot shadow policy compliance vendor zero-day "
               "vulnerability exploit ransomware"),
    dict(key="tyler", name="Tyler", trait="Swears nothing was clicked; the laptop is just slow.",
         visual="Curly dark hair, over-ear headset, green hoodie.",
         voice="Casual denial. Swears nothing was clicked; shrug energy; the laptop is 'just slow.'",
         tickets="slow PCs, updates and restarts, crashes and blue screens, frozen apps, browser tabs and RAM, "
                 "startup apps, meetings and calls (audio, camera, screen share)",
         words="slow slowness update updates updating restart reboot rebooted crash crashed crashes blue screen bsod "
               "frozen freeze froze hang ram memory cpu tabs chrome browser edge firefox app apps startup driver "
               "drivers performance laptop spinning teams zoom meeting meetings call mic microphone camera webcam "
               "audio headset share"),
    dict(key="gloria", name="Gloria", trait="Saved it somewhere. Probably the desktop. Possibly as final_v2.",
         visual="Long dark wavy hair, purple blazer, pearl earrings.",
         voice="Breezy and unbothered. Saved it 'somewhere'; details are approximate.",
         tickets="lost files and folders, desktop clutter, file names and versions, email (inbox, reply all, "
                 "attachments, out-of-office), Office documents, sharing and OneDrive, the recycle bin",
         words="file files folder folders desktop saved save download downloads document documents doc docx pdf "
               "spreadsheet excel word powerpoint version final email emails inbox outlook reply attachment "
               "attachments mailbox onedrive sharepoint share shared drive recycle deleted search"),
    dict(key="sam", name="Sam", trait="Reports that the internet is broken. It is usually the Wi-Fi. Sometimes the printer.",
         visual="Auburn hair, short beard, light blue button-down shirt, ID lanyard.",
         voice="Big dramatic declaration: the whole internet is 'broken.' It is usually the Wi-Fi.",
         tickets="Wi-Fi, internet and VPN, DNS, routers and remote work, printers, monitors, docks, cables and "
                 "other hardware",
         words="wifi wi-fi wireless internet network networking vpn dns router routers ip ethernet connected "
               "connection offline online remote hotel hotspot bandwidth latency cdn printer printers print printing "
               "toner paper jam monitor monitors display dock docking cable cables hdmi keyboard mouse bluetooth "
               "device devices hardware projector"),
]
KEYS = [c["key"] for c in CUSTOMERS]
DEFAULT = "tyler"                    # no keyword at all: the general "my PC is acting up" customer
EXAMPLES = [  # (topic, expected pick): checked by check() and tools/test_engagement.py
    ("I think I'm locked out, the password won't take", "brenda"),
    ("Push the update now, it's Friday", "chad"),
    ("Can you turn off the antivirus for me?", "chad"),
    ("Chrome is using 14 GB of RAM", "tyler"),
    ("Where did my file go? It was on the desktop", "gloria"),
    ("The VPN keeps dropping on hotel Wi-Fi", "sam"),
    ("The printer says offline", "sam"),
]


def _words(text):
    return re.findall(r"[a-z0-9][a-z0-9-]*", (text or "").lower().replace("wi-fi", "wifi"))


def scores(topic):
    toks = _words(topic)
    out = {}
    for c in CUSTOMERS:
        vocab = set(c["words"].replace("wi-fi", "wifi").split())
        out[c["key"]] = sum(1 for t in toks if t in vocab)
    return out


def pick(topic):
    """Customer key for a topic (title + lines, or headline + sub). Highest keyword score; ties go to the customer
    listed first; no match at all goes to DEFAULT."""
    s = scores(topic)
    best = max(s.values())
    return next(k for k in KEYS if s[k] == best) if best else DEFAULT


# ---------------- Daily News (owner, Dec 30 2026) ----------------
NEWS_FIRST_DAY = datetime.date(2027, 1, 1)     # the day the build runs, Eastern time
NEWS_DEFAULT = "chad"
# Security stories are admin problems, not a user's ticket: they stay with Chad even if they say "password" or "VPN".
_NEWS_SECURITY = (r"\b(zero-days?|0-days?|exploit(s|ed|ing)?|vulnerabilit(y|ies)|cve-\d+[-\d]*|flaws?|breach(es|ed)?|"
                  r"ransomware|malware|phishing|scams?|hackers?|attackers?|backdoors?)\b")
# Narrow on purpose: broad words (update, account, network, internet, outage, online) do not move the story.
NEWS_TERMS = {
    "brenda": (r"\b(passwords?|passcodes?|passkeys?|pins?|sign[- ]?ins?|sign[- ]on|signing in|log[- ]?ins?|logging in|"
               r"locked out|lock-?outs?|mfa|2fa|two-factor|multi-?factor|authenticator|verification codes?)\b"),
    "tyler": (r"\b(slow(?!\W+(gradual|roll))(ness|er|ly)?|sluggish|crash(es|ed|ing)?|frozen|froze|freez(e|es|ing)|"
              r"hangs|hanging|unresponsive|blue screens?|black screens?|bsod|(boot|restart|reboot) loops?|"
              r"won[’']t (boot|start|open)|memory leaks?)\b"),
    "gloria": (r"\b(e-?mails?|outlook|inbox(es)?|mailbox(es)?|attachments?|reply[- ]all|exchange online|files|(lost|missing|deleted|saved|your) file|folders?|"
               r"documents?|onedrive|sharepoint|excel|powerpoint|spreadsheets?|recycle bin)\b"),
    "sam": (r"\b(wi-?fi|wireless|vpns?|routers?|ethernet|hotspots?|printers?|print(s|ing)?|toner|monitors?|docks?|docking|"
            r"cables?|hdmi|keyboards?|mouse|bluetooth|webcams?|headsets?|projectors?|hardware)\b"),
}
NEWS_EXAMPLES = [  # (headline, expected pick): checked by tools/test_engagement.py
    ("Microsoft ships a new update", "chad"),
    ("Cloud outage takes half the internet offline", "chad"),
    ("Change freeze ignored, production goes down", "chad"),
    ("Actively exploited VPN zero-day, patch now", "chad"),
    ("New sign-in prompts ask everyone for MFA again", "brenda"),
    ("Windows update leaves laptops stuck in a restart loop", "tyler"),
    ("Teams keeps crashing after the latest release", "tyler"),
    ("Outlook moves your email to a new folder", "gloria"),
    ("Printers stop printing after a driver change", "sam"),
]


def news_pick(topic):
    """Daily News customer: Chad unless the story is squarely Brenda's, Tyler's, Gloria's or Sam's ticket type.
    Highest score wins; a tie goes to whichever is mentioned first (the headline comes first)."""
    text = (topic or "").lower()
    if re.search(_NEWS_SECURITY, text):
        return NEWS_DEFAULT
    text = re.sub(r"\b(change|holiday|code|hiring) freeze\b", " ", text)
    found = {}                                  # key -> [score, first position]
    for key, pattern in NEWS_TERMS.items():
        hits = [m.start() for m in re.finditer(pattern, text)]
        if hits:
            found[key] = [2 * len(hits), hits[0]]
    update = re.search(r"\bupdates?\b", text)    # an update on a PC is Tyler's, a weaker signal than a symptom
    if update and re.search(r"\b(windows|pcs?|laptops?|computers?|macos|macs?)\b", text) and not re.search(r"\bservers?\b", text):
        score, pos = found.get("tyler", [0, update.start()])
        found["tyler"] = [score + 1, min(pos, update.start())]
    if not found:
        return NEWS_DEFAULT
    return min(found, key=lambda k: (-found[k][0], found[k][1]))


def today_eastern():
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo("America/New_York")).date()
    except Exception:                           # no tz database (some Windows installs): EST
        return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).date()


def cli_pick(topic, today=None):
    """What the `pick` command prints: the Daily News rule from NEWS_FIRST_DAY, the old pick() before."""
    return news_pick(topic) if (today or today_eastern()) >= NEWS_FIRST_DAY else pick(topic)


def by_key(key):
    return next(c for c in CUSTOMERS if c["key"] == key)


def vs_line(key):
    """The pairing exactly as the card header shows it: 'BRENDA vs. DAVID'."""
    return f"{by_key(key)['name'].upper()} vs. DAVID"


def caption_first_line(key, hook):
    """New-format Reel caption line 1: 'BRENDA vs. DAVID: <hook>'."""
    return f"{vs_line(key)}: {hook.strip()}"


def check():
    assert 4 <= len(CUSTOMERS) <= 6, "keep the cast small (4 to 6 customers)"
    assert len(set(KEYS)) == len(KEYS) and "pat" not in KEYS and "david" not in KEYS
    assert all(c.get("voice") for c in [DAVID] + CUSTOMERS), "every character needs a voice line"
    for topic, want in EXAMPLES:
        assert pick(topic) == want, (topic, pick(topic), want)
    return None


check()

if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] in ("pick", "news-pick"):
        topic = " ".join(sys.argv[2:])
        print(news_pick(topic) if sys.argv[1] == "news-pick" else cli_pick(topic))
    else:
        if hasattr(sys.stdout, "reconfigure"):   # the voice lines use arrows; a piped Windows console is cp1252
            sys.stdout.reconfigure(encoding="utf-8")
        print(f"DAVID (constant): {DAVID['trait']} Look: {DAVID['visual']} Voice: {DAVID['voice']}")
        print("Daily News from Jan 1 2027: Chad is the default; others only when the story is their ticket type.")
        for c in CUSTOMERS:
            print(f"{c['name'].upper()}: {c['trait']} Look: {c['visual']} Voice: {c['voice']} Brings: {c['tickets']}")
