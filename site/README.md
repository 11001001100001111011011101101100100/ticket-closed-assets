# Ticket Closed website

Static site built from this repo. It shows posts from December 2026 on that the month CSVs mark as posted. It posts nothing to social media. The share image and favicons in site/static/ are drawn by site/make_brand_assets.py; rerun it only when the art changes.
Not turned on yet: the workflow runs only once this is on `main` and Pages is enabled.

- `build_site.py`: `python3 site/build_site.py --repo . --out <folder> --live` (needs Pillow)
- `index.html`: page template
- `post.html`, `noon.html`, `fix.html`, `episode.html`, `page.html`, `404.html`: templates for the News and Reel, Noon Ticket, Fix, episode/Quick Scan/Full Scan, info and not-found pages (`episode_pages.py`)
- `static/share.js`: the Share button (device share sheet, or copy the link)
- `static/random.js`: the Random button under each post; the build writes its page list to `pages.js`
- Episode pictures are the opening frame of the repo video; without the file, YouTube's thumbnail is used
- `../.github/workflows/pages.yml`: rebuilds when a CSV changes and after each post time

## Quick Scan and Full Scan
- A youtube.csv row with Slot `Recap` shows as **Quick Scan, Week N: <story title>** plus the date, at `/quick-scan/DATE/`. Week 1 is Sun Jan 3, 2027.
- Slot `Monthly Recap` shows as **Full Scan — <Month Year>** at `/full-scan/YYYY-MM/`.
- The story title comes from the row's `YouTube title`. A row appears once its status is `Posted` and it has a video ID or URL.

## Meet the cast
- `/cast/` is written by `episode_pages.py` (names and lines in `CAST`); pictures are cut from `characters/*-v2.webp`.
- December News and Reels use older character art, so their share pictures are drawn from the current sheets. From Jan 1, 2027 the post's own card or cover is used.

## RSS feed
- `/feed.xml` holds the newest 30 Fix of the Day posts with their full text (`write_feed` in `episode_pages.py`). It follows the same rule as the site: a fix appears once the month CSV marks it as posted.
- The home page and Fix pages name the feed in their head, and every footer links to it.

## Early Noon Tickets (Dec 4-28, 2026)
- These were two-panel comics whose text files hold only the caption. The words on each poster are in `early-noon.json`, which does not change.
- Their share pictures are drawn from the current character sheets.
- Dec 1-3 were posted by hand and are not listed.

## Early Reels (Dec 1-18, 2026)
- Their text files have no "<NAME> vs. DAVID" line, so the hook line and question come from the caption.
- Dec 1-3 are text cards with no coworker. Dec 1-7 have no cover file, so their picture is a frame of the video.
- Dec 3 was posted by hand, so it is listed in `EARLIER_REELS` in `build_site.py`.

## Turn it on (owner)

1. Buy the domain and merge this branch into `main`.
2. GitHub repo > Settings > Pages > Source: **GitHub Actions**, then enter the custom domain and save.
3. DNS (Cloudflare, "DNS only"): `A` records for the root to 185.199.108.153, 185.199.109.153,
   185.199.110.153, 185.199.111.153; `CNAME` `www` to `<account>.github.io`.
4. When GitHub offers it, turn on **Enforce HTTPS**.

No CNAME file is needed when Pages is published by a workflow.
The published site limit is 1 GB; Reel videos are copied into it, so check the size once a year.

## Story form and privacy page
- `/submit/` and `/privacy/` are built from `site/pages/*.html` inside `site/page.html` by `episode_pages.py`.
- The form posts straight to Jotform form 263643498759073 (the TicketClosed Jotform account). Stories stay in Jotform; nothing reads them into the site or any poster.
- Jotform free plan: 100 submissions a month. If you change a field there, update the field names in `site/pages/submit.html`.

## Click counts (Umami events)
- `static/track.js` sends `episode-play`, `recap-play`, `submit-tap` and `story-send`; `static/share.js` sends `share`. See them in Umami under Events.
- If you add another event, update `pages/privacy.html`.

## Google Search Console
- The `google-site-verification` meta tag in `site/index.html` proves ownership. Removing it un-verifies the property.
