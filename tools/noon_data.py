"""Noon (12 PM) memes, new format from 2026-12-10: one original manga "USER vs. IT" joke per day, NOT the 8 PM Reel's scene.
Fields: date, customer (brenda|chad|gloria|pat|sam|tyler), title (red tag), user (speech bubble), thought (David's bubble),
res (printed after "Ticket closed. "), sfx (corner text), clock ((h, m) or None), stamp (small stamp text),
hook (caption line 1), q (caption question), tags (exactly 5 hashtags), src (optional idea source).
Rules: original wording; no real people or logos; David addresses customers by name, never Sir/Ma'am; no customer pronouns.
Build: python tools/noon_factory.py <repo_root> <char_dir> [YYYY-MM-DD ...]"""


def N(date, customer, title, user, thought, res, sfx, stamp, hook, q, tags, clock=None, src=None):
    assert len(tags.split()) == 5, date
    return dict(date=date, customer=customer, title=title, user=user, thought=thought, res=res, sfx=sfx, clock=clock,
                stamp=stamp, hook=hook, q=q, tags=tags, src=src)


NOON = [
    N("2026-12-10", "tyler", "It updated by itself",
      "It restarted by itself last night! It never even asked me!",
      "Tyler, it asked nine times. You picked \"later\" nine times. On the tenth, it picked \"now.\"",
      "(Resolution: updates installed. Work gets saved first now.)", "REMIND ME LATER x9", "UPDATED",
      "It did ask. Nine times. 🔄", "How many times have you clicked \"remind me later\" this week?",
      "#ITHumor #WindowsUpdate #HelpDesk #TechSupport #ITLife", src="OS idea #1, Dec 9 page review"),
    N("2026-12-11", "gloria", "\"I'm the only user!\"",
      "It won't let me delete my own file! I'm the only one who uses this PC!",
      "Gloria, you use it. The company owns it. Using it doesn't make you the admin.",
      "(Resolution: IT deleted it. Gloria stays a standard user.)", "ACCESS DENIED", "LEAST PRIVILEGE",
      "Only user ≠ admin. 🔒", "Who's really the admin on your PC: you, or the PC?",
      "#ITHumor #SysAdmin #HelpDesk #TechSupport #ITLife", src="OS idea #8, Dec 9 page review"),
    N("2026-12-12", "sam", "Task Manager froze too",
      "Everything froze, so I opened Task Manager. Now Task Manager is frozen!",
      "Sam, the fire extinguisher just caught fire. Time to hold the power button.",
      "(Resolution: hard restart. Everything thawed.)", "(NOT RESPONDING)", "THAWED",
      "When the fixer needs fixing. 🧊", "What do you do when the thing that fixes frozen things is frozen?",
      "#ITHumor #TaskManager #HelpDesk #TechSupport #ITLife", src="OS idea #10, Dec 9 page review"),
]
