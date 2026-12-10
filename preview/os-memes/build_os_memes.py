"""
Ticket Closed: 3 OS-themed noon meme PREVIEWS (manga "USER vs. IT"), built 2026-12-10 for David's review.
NOT scheduled. Not in the dated month tree, schedule.csv or any posting job.
Ideas from the Dec 9 2026 Facebook page review (Summary 2: #1 The update, #8 Permissions, #10 Task Manager); jokes rewritten as original text.
Uses tools/manga_factory.py unchanged. Run from the repo root:
    python preview/os-memes/build_os_memes.py <char_dir>
<char_dir> holds <key>_character.png/PNG for the cast + ticket_closed_logo.png (same as manga_factory.py).
"""
import os, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import manga_factory as mf  # noqa: E402

MEMES = [
    dict(slug="os-meme-1_update", date="preview-update", customer="tyler", title="It updated by itself",
         user="It restarted by itself last night! It never even asked me!",
         thought="Tyler, it asked nine times. You picked \"later\" nine times. On the tenth, it picked \"now.\"",
         res="(Resolution: updates installed. Work gets saved first now.)", sfx="REMIND ME LATER x9", clock=None, stamp="UPDATED",
         q="How many times have you clicked \"remind me later\" this week?"),
    dict(slug="os-meme-2_permissions", date="preview-permissions", customer="gloria", title="\"I'm the only user!\"",
         user="It won't let me delete my own file! I'm the only one who uses this PC!",
         thought="Gloria, you use it. The company owns it. Using it doesn't make you the admin.",
         res="(Resolution: IT deleted it. Gloria stays a standard user.)", sfx="ACCESS DENIED", clock=None, stamp="LEAST PRIVILEGE",
         q="Who's really the admin on your PC: you, or the PC?"),
    dict(slug="os-meme-3_task-manager", date="preview-taskmgr", customer="sam", title="Task Manager froze too",
         user="Everything froze, so I opened Task Manager. Now Task Manager is frozen!",
         thought="Sam, the fire extinguisher just caught fire. Time to hold the power button.",
         res="(Resolution: hard restart. Everything thawed.)", sfx="(NOT RESPONDING)", clock=None, stamp="THAWED",
         q="What do you do when the thing that fixes frozen things is frozen?"),
]

if __name__ == "__main__":
    char_dir = sys.argv[1]
    logo = Image.open(os.path.join(char_dir, "ticket_closed_logo.png")).convert("RGB")
    for m in MEMES:
        mf.build_meme(m, os.path.join(HERE, m["slug"] + ".png"), os.path.join(HERE, m["slug"] + ".jpg"), char_dir, logo)
        print("built", m["slug"], flush=True)
