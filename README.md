# Ticket Closed: IT Memes - content assets (public)

Public host for post media so Windsor.ai can fetch it by URL. Raw URL:
`https://raw.githubusercontent.com/11001001100001111011011101101100100/ticket-closed-assets/main/<path>`

## Layout
`<year>/<MM-Month>/{daily-news,daily-meme,daily-fix,daily-reel}/` plus `schedule.csv` in each month.
Nov 2026 to Dec 2027. Files are named date first:
- `YYYY-MM-DD_news.txt|png|jpg|mp4` 6:00 AM satire card (made that morning); manga look Dec 5 to Dec 31 2026 (tools/news_manga.py); bold look with the v2 cast from Jan 1 2027 (tools/news_direction_b.py, fonts in tools/fonts/). Daily News casting from Jan 1 2027: Chad and David anchor (characters/README.md). Those videos hold the finished card still; only Jan 2 2027 keeps the panel reveal, as a test. Carousel days also get a TikTok video of the cards, with its txt and tiktok.csv row (tools/carousel_video.py). From Dec 14 2026 also a 1080x1920 ~13 s video (tools/news_to_video.py) that David posts by hand
- `YYYY-MM-DD_meme.png|jpg|txt|mp4` 12:00 PM, 1080x1350 manga "<NAME> vs. DAVID" (1080x1080 navy style before Dec 4 2026). From Dec 14 2026 the noon job posts the 1080x1920 ~11 s video `_meme.mp4` (noon_factory.py --video)
- `YYYY-MM-DD_fix.jpg|txt|mp4` 2:00 PM, 1080x1350, FB and IG captions in the txt; manga "DAVID'S FIX" look from Dec 4 2026 (tools/fix_manga.py). `_fix.mp4` 1080x1920 12 s video (tools/fix_to_video.py) from Dec 14 2026
- `YYYY-MM-DD_reel.mp4|txt` 8:00 PM, 1080x1920, about 11 s, manga look with original built-in sound from Dec 4 2026; customer shown by character name ("BRENDA vs. DAVID") from Dec 14 2026
- `YYYY-MM-DD_reel_cover.jpg` Reel cover, 1080x1920 (title, faces and stamp inside the IG 3:4 grid crop), from Dec 8 2026 (tools/reel_cover.py). Used as IG `cover_url` and FB Reel thumbnail when present

`schedule.csv` columns: Date, Day, Time, Slot, File, Raw URL, FB caption, IG caption, FB status, IG status, Notes.

Every caption not yet posted ends with `More at ticketcloseditmemes.com` above the hashtags (owner, Dec 31, 2026). `tools/site_line.py` adds it and `.github/workflows/site-line.yml` runs it after each push, so builders do not have to. The website leaves the line out of its own pages.

## Status
Memes/Reels made through 2027-01-31 (Nov 19 on), Fix of the Day through 2027-01-31. Dec 14 2026 to Jan 31 2027 rebuilt Dec 13 2026 with character names, plus meme and fix videos. Dec 19 2026 to Jan 31 2027 rebuilt Dec 18 2026 in the new engagement format (tools/golive.py 1.1): lived-moment closing questions, Fix #N (Dec 19 = #28), loop end frame on every video, PINNED COMMENT block in each txt, Reel customer from the cast bible (tools/reel_update_records.py writes the Reel captions). Feb to Dec 2027 are empty skeleton rows.
`tools/` holds the generators: manga_factory + manga_data + reel_audio (current memes/Reels, Dec 4 2026 on), reel_cover (Reel covers), manga_update_records, news_manga (Daily News entry point; draws the Dec 2026 look itself) + news_direction_b (current Daily News look, from Jan 1 2027), fix_manga (current Fix of the Day look) + fix_card (old look) + fix data, build_month_tree, and the retired meme_factory.

Posting: since 2026-12-04 every slot is posted by Claude scheduled jobs via Windsor (Meta Business Suite scheduler retired). Do not put private files here: the repo is public.
`reels/ticket_closed_reel_5.mp4` is temporary (tonight's Instagram Reel) and gets deleted after it posts.
