# Standbyprime — nightly post (repo-driven)

This section drives the nightly Standbyprime Facebook post the same way the rest of
this repo drives Ticket Closed: Muse delivers content here, the boxes post it.

**Page:** Standbyprime (facebook.com/standbyprime), Page ID 530677893805904
**Slot:** nightly, 7:00 PM ET
**Business:** generator repair/maintenance, Richmond & Central VA, call/text (804) 312-7473, 24/7 emergency service

## Files

- `schedule.csv` — one row per night. This is the contract between Muse and the poster.
- `posts/YYYY-MM-DD.txt` — the exact caption for that night.
- `posts/YYYY-MM-DD.jpg` — the square graphic for that night.

## schedule.csv columns

Date, Time (ET), Topic, Caption file, Image file, Facebook status, Post ID, Post URL, Notes

## Facebook status values (poster MUST follow these exactly)

- *(blank)* — not ready. Leave the row completely alone.
- `To post` — ready. Post it.
- `POSTING since <ISO timestamp> by <box name>` — claimed. A box writes this BEFORE
  posting so the other box does not double-post. A claim older than 40 minutes is stale
  and may be re-claimed.
- `Posted YYYY-MM-DD` — done. Post ID and Post URL filled in by the poster.

Muse never edits a status, Post ID, or Post URL cell the boxes wrote, except in the fallback
below. The boxes never edit the caption or image files.

## Muse fallback (only when the boxes did not post)

Muse delivers the caption, the graphic and the row (status `To post`) before 6:30 PM ET and
does not post at 7 PM. At **8:45 PM ET** (the boxes stop at 8:30) Muse reads tonight's row:

1. Status starts `Posted`: the boxes did it. If Notes says `PIN FAILED`, pin that post. Nothing else.
2. Anything else (`To post`, `POSTING since ...`, or Notes with `FAILED`, `MISSING FILE` or
   `CHECK PAGE`), or no row at all: **look at the Page first.** If tonight's post is already there,
   do not post; pin it and record it on the row.
3. Only if it is not on the Page: post it, pin it, and set status `Posted YYYY-MM-DD`, Post ID,
   Post URL, Notes `Posted by Muse fallback`.

Muse never posts before 8:45 PM, so it can't race the boxes.

## Poster behavior (tc-gvm primary, HermesBox backup ~30 min later)

1. Poll `schedule.csv` on `main` during the evening window (about 6:45–8:30 PM ET).
2. For a row whose status is `To post` and whose time has arrived: claim it, fetch the
   caption `.txt` and image `.jpg` from this repo, post BOTH to the Standbyprime Page
   (photo post with the caption as the message) via the Meta Graph API.
3. Pin the new post to the top of the Page's pinned posts. If the Graph API route you
   have cannot pin, post anyway and write `PIN FAILED` in Notes — do not skip the post.
   (Seen 12/30: the Graph API refuses the pin on this Page, so expect `PIN FAILED` every night; Muse pins it at 8:45 PM.)
4. Write back: status `Posted YYYY-MM-DD`, Post ID, Post URL. Commit and push.
5. If the caption or image file is missing, do NOT post; write `MISSING FILE` in Notes.

## What the poster does NOT do

- No profile share (Muse shares the posted link to David's profile after verifying).
- No group shares (Muse handles those, checking group rules first).
- No comment replies. Ever.
- No other pages, no other content. Standbyprime rows only.

## Secrets

The Standbyprime Page access token lives on the box only (same handling as the
Ticket Closed Page token). Never commit a token, key, or password to this repo.
