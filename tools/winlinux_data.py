"""Windows vs Linux review set (built 2026-12-10): 6 ORIGINAL manga "USER vs. IT" memes for David's review.
NOT scheduled and NOT in any month tree. Joke engine: take a technical term literally, or collide two familiar things.
Fields match noon_data.py, except id (WL-01..) replaces date: id, customer, title, user, thought, res, sfx, stamp,
hook (caption line 1), q (caption question), tags (exactly 5 hashtags), engine (which joke engine).
Rules: original wording; no real people or logos; David addresses customers by name, never Sir/Ma'am; no customer pronouns.
Build: python tools/winlinux_factory.py <repo_root> <char_dir>"""


def W(id, customer, title, user, thought, res, sfx, stamp, hook, q, tags, engine):
    assert len(tags.split()) == 5, id
    return dict(id=id, date=id, customer=customer, title=title, user=user, thought=thought, res=res, sfx=sfx,
                clock=None, stamp=stamp, hook=hook, q=q, tags=tags, engine=engine)


WINLINUX = [
    W("WL-01", "chad", "Windows Update ate Linux",
      "I installed Linux next to Windows. Then Windows updated and Linux just vanished!",
      "Chad, you gave two roommates one apartment. Windows changed the locks while Linux was out.",
      "(Resolution: boot menu restored. Both roommates have keys again.)", "WHERE'S MY BOOT MENU?", "DUAL-BOOTING",
      "Two roommates. One lock. 🔑", "Dual-booters: has an update ever kicked the other OS out?",
      "#ITHumor #Linux #Windows #DualBoot #SysAdmin", "collide: dual boot vs roommates"),
    W("WL-02", "gloria", "Wine is not a beverage",
      "IT said my Windows app needs Wine to run on Linux. I poured a glass. Still won't open.",
      "Gloria, Wine is a program. The glass fixes the user, not the app.",
      "(Resolution: Wine installed. App opened. Glass optional.)", "*POUR*", "UNCORKED",
      "Wrong kind of Wine. 🍷", "What's the most literal way you've seen someone follow IT instructions?",
      "#ITHumor #Linux #Windows #HelpDesk #TechSupport", "literal term: Wine"),
    W("WL-03", "sam", "sudo is not \"please\"",
      "The Linux box said permission denied, so I typed \"please\" in front of the command.",
      "Sam, close. The magic word is sudo. And it wants your password, not your manners.",
      "(Resolution: right account, right group. Manners optional.)", "PERMISSION DENIED", "ELEVATED",
      "Saying please doesn't make you root. 🙏", "What's the politest thing you've ever typed into a terminal?",
      "#ITHumor #Linux #SysAdmin #HelpDesk #TechSupport", "literal term: sudo as a magic word"),
    W("WL-04", "tyler", "Everything is a file",
      "You said on Linux everything is a file. So I tried to email the printer as an attachment.",
      "Tyler, to Linux it's a file. To email it's a 40-pound attachment.",
      "(Resolution: printer added the normal way. Inbox spared.)", "ATTACHMENT TOO LARGE", "PRINTING",
      "Technically, it IS a file. 🖨️", "What's the weirdest thing someone tried to attach to an email?",
      "#ITHumor #Linux #Printer #TechSupport #ITLife", "literal term: everything is a file"),
    W("WL-05", "brenda", "Kernel panic",
      "The screen says KERNEL PANIC in big letters. Should I panic too?",
      "Brenda, only one of you gets to panic. The kernel called it first.",
      "(Resolution: bad driver rolled back. Nobody panics.)", "KERNEL PANIC", "CALM AGAIN",
      "It called dibs on panicking. 😱", "Blue screen or kernel panic: which one scares you more?",
      "#ITHumor #Linux #Windows #SysAdmin #TechSupport", "literal term: kernel panic"),
    W("WL-06", "pat", "Parade vs. ninja updates",
      "The Windows PC sat on \"Working on updates, 27%\" for an hour. The Linux one updated and never said a word!",
      "Pat, one updates like a ninja. The other updates like a parade, with you as the audience.",
      "(Resolution: both patched. Only one wanted an audience.)", "WORKING ON UPDATES 27%", "PATCHED",
      "One sneaks. One throws a parade. 🥷", "Which OS update has wasted more of your mornings?",
      "#ITHumor #Linux #WindowsUpdate #SysAdmin #ITLife", "collide: OS updates vs ninja and parade"),
]
