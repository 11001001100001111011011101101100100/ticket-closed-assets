# Ticket Closed: IT Memes - content assets (public)

Public host for post media so Windsor.ai can fetch it by URL. Raw URL:
`https://raw.githubusercontent.com/11001001100001111011011101101100100/ticket-closed-assets/main/<path>`

## Layout
`<year>/<MM-Month>/{daily-news,daily-meme,daily-fix,daily-reel}/` plus `schedule.csv` in each month.
Nov 2026 to Dec 2027. Files are named date first:
- `YYYY-MM-DD_news.txt|png|jpg` 6:00 AM satire card (made that morning); manga look from Dec 5 2026 (tools/news_manga.py)
- `YYYY-MM-DD_meme.png|jpg|txt` 12:00 PM, 1080x1350 manga "USER vs. IT" (1080x1080 navy style before Dec 4 2026; use the JPG for Instagram)
- `YYYY-MM-DD_fix.jpg|txt` 2:00 PM, 1080x1350, FB and IG captions in the txt; manga "DAVID'S FIX" look from Dec 4 2026 (tools/fix_manga.py)
- `YYYY-MM-DD_reel.mp4|txt` 8:00 PM, 1080x1920, about 11 s, manga "USER vs. IT" with original built-in sound from Dec 4 2026
- `YYYY-MM-DD_reel_cover.jpg` Reel cover, 1080x1920 (title, faces and stamp inside the IG 3:4 grid crop), from Dec 8 2026 (tools/reel_cover.py). Used as IG `cover_url` and FB Reel thumbnail when present

`schedule.csv` columns: Date, Day, Time, Slot, File, Raw URL, FB caption, IG caption, FB status, IG status, Notes.

## Status
Memes/Reels made through 2027-01-31 (Nov 19 on), Fix of the Day through 2027-01-31. Feb to Dec 2027 are empty skeleton rows.
`tools/` holds the generators: manga_factory + manga_data + reel_audio (current memes/Reels, Dec 4 2026 on), reel_cover (Reel covers), manga_update_records, news_manga (current Daily News look, from Dec 5 2026), fix_manga (current Fix of the Day look) + fix_card (old look) + fix data, build_month_tree, and the retired meme_factory.

Posting: since 2026-12-04 every slot is posted by Claude scheduled jobs via Windsor (Meta Business Suite scheduler retired). Do not put private files here: the repo is public.
`reels/ticket_closed_reel_5.mp4` is temporary (tonight's Instagram Reel) and gets deleted after it posts.
