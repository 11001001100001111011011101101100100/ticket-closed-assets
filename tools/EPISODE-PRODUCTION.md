# CHAD vs. DAVID — Episode Production Guide

Single source of truth for how episodes are made. Update this file whenever the process changes, and log the change in `characters/CHANGELOG.md`.

## Format
- Vertical 9:16, 720×1280, MP4, ~11–15 seconds per daily episode.
- **FULL COLOR manga/anime style. Never black-and-white.** (B/W in Episodes 3–4 was an error, corrected Dec 28, 2026.)
- Structure: Scene 1 setup (on-screen text "Episode N" + "STATUS: <topic>"), Scene 2 escalation, Scene 3 David deadpan punchline (exact scripted line), end card on black.
- CATCHPHRASE RITUAL (owner, Dec 30, 2026 — every episode from Episode 6 on): Chad speaks FIRST, opening line verbatim every time: "David. You're gonna wanna see this." David's recurring despair line, delivered FLAT and weary when the damage becomes clear — the owner voice-noted the tone Dec 30, 2026: deadpan, tired, understated; the "!" lives in the words, never in the volume — David does not shout (before the scripted punchline): "Chad. What are we doing here!" The scripted episode punchline and the TICKET CLOSED stamp still close the episode. Recaps: Chad's opener starts the story; David's line lands at the biggest disaster beat.
- THE TWO TONES (owner, Dec 30, 2026): Chad delivers BRIGHT and animated — confident and upbeat at the start, talking himself into it; his energy rises as it goes wrong: sure → worried → quietly terrified. He is the volume. David delivers FLAT, low and weary — deadpan, seen it all twice, never raises his voice; the worse it gets, the quieter he gets. The contrast is the joke: Chad brings the energy up, David drops it dead. This applies to episodes AND to how their lines are written on Daily News cards.
- End card, exact text: `TICKET CLOSED` / `New episode daily — follow for Episode N+1` / `Also on TikTok + Instagram + YouTube @ticketclosed_itmemes`.
- David's line is scripted verbatim in the generation brief; verify audio presence and mouth movement on the take (no local speech-to-text, so flag that the check is level/movement, not a transcript).

## Characters
See `characters/README.md`. Reference sheets live in `characters/`:
- `david-dimensional-sheet-v2.webp` — David's standard look from Episode 5 on (v2 sheet approved by owner Dec 30, 2026; richer dimensional manga shading).
- `chad-shaver-reference-sheet-v2.webp` — Chad from Episode 6 on, played by Chad Shaver (likeness approved Dec 28, 2026; v2 sheet approved Dec 30, 2026).
- `chad-reference-sheet.webp` — the original cartoon Chad, Episodes 1–5 only (retired).
- Daily News / Reel cast sheets (all v2, approved Dec 30, 2026): `brenda-reference-sheet-v2.webp`, `gloria-reference-sheet-v2.webp`, `tyler-reference-sheet-v2.webp`, `sam-reference-sheet-v2.webp`, `pat-reboot-reference-sheet-v2.webp`. Chad Shaver is the one Chad in ALL content (owner ruling Dec 30, 2026) — episodes, Daily News and Reels; the old manager design is retired.

## Schedule & posting
- Daily episodes post ~9:58 AM ET as EXTRAS. They never touch the 4 main slots (6 AM Daily News, 12 PM meme, 2 PM Fix, 8 PM Reel).
- Weekly recap Sundays ~6 PM ET: a single newly generated 60–90s complete story with one arc (NOT stitched clips); the week's punchlines re-rendered as story beats, David narrates, one new ending payoff.
- Posting routes, live-test exceptions, and the repo-driven cutover (tc-gvm posts all platforms once verified) are tracked in the ops repo — check there before changing any route.

## MP4 delivery to this repo
Muse cannot push binaries directly. Standing route: publish the MP4 to Muse storage (2-hour link), push `<year>/<MM-Month>/daily-episode/YYYY-MM-DD_episode.mp4.url` containing only the link; the box fetcher replaces it with the .mp4, then the link is deleted. A `.mp4.url.error` file means the fetch failed — report it.

## Episode log
Episode list, topics, lines, and status are kept by Muse in the goal workspace (`episodes.md`) and summarized in `characters/CHANGELOG.md` when a production change lands.
