# CHAD vs. DAVID — Episode Production Guide

Single source of truth for how episodes are made. Update this file whenever the process changes, and log the change in `characters/CHANGELOG.md`.

## Format
- Vertical 9:16, 720×1280, MP4, exactly 20 seconds per daily episode (owner, Dec 31, 2026 — episodes were 11–15s through Episode 6; 20s chosen because YouTube and TikTok are the money platforms and ~20s is their best-performing band).
- **FULL COLOR manga/anime style. Never black-and-white.** (B/W in Episodes 3–4 was an error, corrected Dec 28, 2026.)
- Structure: Scene 1 setup (on-screen text "Episode N" + "STATUS: <topic>"), Scene 2 escalation, Scene 3 David deadpan punchline (exact scripted line), end card on black.
- CATCHPHRASE RITUAL (owner, Dec 30, 2026 — every episode from Episode 6 on): Chad speaks FIRST, opening line verbatim every time: "David. You're gonna wanna see this." David's recurring despair line, delivered FLAT and weary when the damage becomes clear — the owner voice-noted the tone Dec 30, 2026: deadpan, tired, understated; the "!" lives in the words, never in the volume — David does not shout (before the scripted punchline): "Chad. What are we doing here!" The scripted episode punchline and the TICKET CLOSED stamp still close the episode. Recaps: Chad's opener starts the story; David's line lands at the biggest disaster beat.
- THE TWO TONES (owner, Dec 30, 2026): Chad delivers BRIGHT and animated — confident and upbeat at the start, talking himself into it; his energy rises as it goes wrong: sure → worried → quietly terrified. He is the volume. David delivers FLAT, low and weary — deadpan, seen it all twice, never raises his voice; the worse it gets, the quieter he gets. The contrast is the joke: Chad brings the energy up, David drops it dead. This applies to episodes AND to how their lines are written on Daily News cards.
- End card, exact text: `TICKET CLOSED` / `New episode daily — follow for Episode N+1` / `Also on TikTok + Instagram + YouTube @ticketclosed_itmemes`.
- David's line is scripted verbatim in the generation brief; verify audio presence and mouth movement on the take (no local speech-to-text, so flag that the check is level/movement, not a transcript).

## Voices (owner, Dec 31, 2026 — REQUIRED)
- From Episode 7 on (and for all weekly recaps), episodes are built WITH spoken dialogue — never text-only over a music bed. Episode 6 was rebuilt voiced on Dec 31, 2026 to set this standard.
- Every on-screen dialogue line must also be spoken via TTS (TTS CLI: `/opt/hatch/bin/tts`).
- Casting: Chad = `avocado_v2:casper`, speed ~106 (bright/animated). David = `avocado_v2:vdc_31875`, speed ~94 (flat/low). Any other character who speaks uses a fitting distinct TTS voice.
- Mix: voices over the music bed, bed ducked to ~0.5 volume under dialogue, voices boosted, loudnorm to about -15 LUFS. Time each spoken line to its panel/segment so the voice lands while that line is on screen.
- Before delivery, verify the final MP4 actually contains spoken dialogue (voice present in the audio, not just music). Do not deliver a silent episode or recap.

## Characters
See `characters/README.md`. Reference sheets live in `characters/`:
- `david-dimensional-sheet-v2.webp` — David's standard look from Episode 5 on (v2 sheet approved by owner Dec 30, 2026; richer dimensional manga shading).
- `chad-shaver-reference-sheet-v2.webp` — Chad from Episode 6 on, played by Chad Shaver (likeness approved Dec 28, 2026; v2 sheet approved Dec 30, 2026).
- `chad-reference-sheet.webp` — the original cartoon Chad, Episodes 1–5 only (retired).
- Daily News / Reel cast sheets (all v2, approved Dec 30, 2026): `brenda-reference-sheet-v2.webp`, `gloria-reference-sheet-v2.webp`, `tyler-reference-sheet-v2.webp`, `sam-reference-sheet-v2.webp`, `pat-reboot-reference-sheet-v2.webp`. Chad Shaver is the one Chad in ALL content (owner ruling Dec 30, 2026) — episodes, Daily News and Reels; the old manager design is retired.

## Public naming — Quick Scan (weekly) + Full Scan (monthly) (owner, Dec 31, 2026)
- The Sunday installment is presented publicly as **"CHAD vs. DAVID — Quick Scan"** — a fast exactly-120-second scan over the week (owner raised it from 90s on Dec 31, 2026, before the first one was built). It is a new episode built from that week's daily episodes as one complete story, not a clip show. (It was briefly named "The Weekly Series" on Dec 31, 2026; Quick Scan replaced it the same day, before anything posted.)
- Numbered by week: Week 1 = Sun Jan 3, 2027, covering Episodes 1–8. Each week gets its own story title (e.g. "Quick Scan, Week 1: <story title>").
- The monthly installment is presented publicly as **"CHAD vs. DAVID — Full Scan"** (e.g. "Full Scan: January 2027") — the deep 480-second scan built from the month's Quick Scan stories (owner raised it from 360s on Dec 31, 2026, before the pilot was built) as one complete story.
- The words "Recap" and "Weekly Series" must NOT appear in public titles, captions, on-screen titles, or website labels.
- Internal plumbing is unchanged: the CSV Slots stay "Recap" / "Monthly Recap" and files keep the `_recap.mp4` / `_monthly-recap.mp4` naming — the boxes and website key off those.

## Schedule & posting
- Daily episodes post ~9:58 AM ET as EXTRAS. They never touch the 4 main slots (6 AM Daily News, 12 PM meme, 2 PM Fix, 8 PM Reel).
- Weekly recap Sundays ~6 PM ET: a single newly generated exactly-120-second complete story with one arc (NOT stitched clips); the week's punchlines re-rendered as story beats, David narrates, one new ending payoff.
- Posting routes, live-test exceptions, and the repo-driven cutover (tc-gvm posts all platforms once verified) are tracked in the ops repo — check there before changing any route.

## MP4 delivery to this repo
Muse cannot push binaries directly. Standing route: publish the MP4 to Muse storage (2-hour link), push `<year>/<MM-Month>/daily-episode/YYYY-MM-DD_episode.mp4.url` containing only the link; the box fetcher replaces it with the .mp4, then the link is deleted. A `.mp4.url.error` file means the fetch failed — report it.

## Episode log
Episode list, topics, lines, and status are kept by Muse in the goal workspace (`episodes.md`) and summarized in `characters/CHANGELOG.md` when a production change lands.
