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

  python tools/cast_bible.py                     print the cast
  python tools/cast_bible.py pick "VPN keeps dropping on hotel Wi-Fi"     -> sam
New-format entries (golive.is_new) must use pick(); manga_data.py refuses a Reel customer that does not match.
"""
import re
import sys

DAVID = dict(key="david", name="David", trait="The help desk tech. Deadpan, patient, seen every ticket twice.",
             visual="Brown swept hair, black rectangular glasses, full beard, lavender shirt, dark green tie.")

# Order matters only for ties: the first customer listed wins.
CUSTOMERS = [
    dict(key="brenda", name="Brenda", trait="Locked out again, sure the password is right.",
         visual="Silver-gray bob, black glasses, pearl earrings, light blue cardigan.",
         tickets="passwords, sign-in, lockouts, MFA codes and prompts, Caps Lock, PINs, account access, recovery keys",
         words="password passwords passcode pin sign-in signin sign login log-in locked lockout lockouts mfa 2fa "
               "authenticator code codes otp caps account accounts credential credentials reset expired expire "
               "bitlocker recovery key keys identity okta entra sso"),
    dict(key="chad", name="Chad", trait="The manager who wants it done now, on a Friday, without the change ticket.",
         visual="Chad Shaver: glasses, short dark hair, gray-white goatee, bright blue shirt, navy striped tie, red scarf.",
         tickets="risky changes, Friday deploys, outages, security shortcuts (turn off the antivirus, admin rights, "
                 "approving the 3 AM prompt), phishing, shadow IT, cloud moves, backups that supposedly exist",
         words="change changes deploy deployment rollout friday freeze outage outages down incident server servers "
               "antivirus defender firewall admin rights phishing phish scam usb security breach patch rollback "
               "cloud migrate migration backup backups restore snapshot shadow policy compliance vendor zero-day "
               "vulnerability exploit ransomware"),
    dict(key="tyler", name="Tyler", trait="Swears nothing was clicked; the laptop is just slow.",
         visual="Curly dark hair, over-ear headset, green hoodie.",
         tickets="slow PCs, updates and restarts, crashes and blue screens, frozen apps, browser tabs and RAM, "
                 "startup apps, meetings and calls (audio, camera, screen share)",
         words="slow slowness update updates updating restart reboot rebooted crash crashed crashes blue screen bsod "
               "frozen freeze froze hang ram memory cpu tabs chrome browser edge firefox app apps startup driver "
               "drivers performance laptop spinning teams zoom meeting meetings call mic microphone camera webcam "
               "audio headset share"),
    dict(key="gloria", name="Gloria", trait="Saved it somewhere. Probably the desktop. Possibly as final_v2.",
         visual="Long dark wavy hair, purple blazer, pearl earrings.",
         tickets="lost files and folders, desktop clutter, file names and versions, email (inbox, reply all, "
                 "attachments, out-of-office), Office documents, sharing and OneDrive, the recycle bin",
         words="file files folder folders desktop saved save download downloads document documents doc docx pdf "
               "spreadsheet excel word powerpoint version final email emails inbox outlook reply attachment "
               "attachments mailbox onedrive sharepoint share shared drive recycle deleted search"),
    dict(key="sam", name="Sam", trait="Reports that the internet is broken. It is usually the Wi-Fi. Sometimes the printer.",
         visual="Auburn hair, short beard, light blue button-down shirt, ID lanyard.",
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
    for topic, want in EXAMPLES:
        assert pick(topic) == want, (topic, pick(topic), want)
    return None


check()

if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "pick":
        print(pick(" ".join(sys.argv[2:])))
    else:
        print(f"DAVID (constant): {DAVID['trait']} Look: {DAVID['visual']}")
        for c in CUSTOMERS:
            print(f"{c['name'].upper()}: {c['trait']} Look: {c['visual']} Brings: {c['tickets']}")
