#!/usr/bin/env python3
"""
ScriptName: ticketpost.py
Author: David
CreatedDate: 12/07/2026
LastModified: 12/31/2026
Version: 1.3.0
Description: Posts the daily Ticket Closed slots (6 AM news, 12 PM meme, 2 PM fix, 8 PM Reel, and, once switched
             on, the CHAD vs. DAVID episode and Sunday recap) to the Facebook Page and Instagram via Graph API v26.0, from the public assets repo (schedule.csv + raw URLs). Duplicate guard
             (local state + live Graph check), status write-back to schedule.csv, Healthchecks.io pings, ntfy alerts.
Tags: facebook, instagram, graph-api, posting, hermesbox, github-actions, healthchecks
Requires: Python 3.8+ standard library only (Linux box or GitHub Actions runner)
RemoteExecution: Yes (systemd timers on HermesBox; GitHub Actions backup)
GUIIntegration: No (status.json is GUI/agent friendly)

Secrets come ONLY from the environment (systemd EnvironmentFile / Actions secrets) and are never printed:
  FB_PAGE_TOKEN      Page access token (needs pages_manage_posts + instagram_content_publish to post)
  GH_STATUS_TOKEN    GitHub token with contents:write on the assets repo (optional; status write-back)
  HC_URL_NEWS / _MEME / _FIX / _REEL / _EPISODE / _RECAP / _BOX   Healthchecks.io ping URLs (optional)
  FB_NTFY_URL / FB_NTFY_TOKEN   ntfy topic (optional, shared with fbreplies)

Commands:
  run --slot news|meme|fix|reel|episode|recap [--dry-run] [--platform facebook|instagram|both] [--date YYYY-MM-DD] [--allow-early]
  due [--min-age-min 40] [--max-age-hours 6] [--dry-run]    post every slot that is past due and missing (backup mode)
  status [--date] [--json] [--remote]                        read-only view of today's slots
  check                                                      token / repo / Healthchecks configuration check, posts nothing
  request-run                                                run the request file written by ticketpost-request (claudeops)
  links [--month YYYY/MM-Month] [--dry-run]                  save missing Facebook / Instagram post addresses in the CSVs
  resolve --slot S --platform facebook|instagram (--posted ID | --repost) [--date] [--dry-run]
                                                             David's answer to a NEEDS_REVIEW alert (run it on the runner named in the alert)
  heartbeat                                                  ping HC_URL_BOX (box alive)
Reel covers (1.0.3): if daily-reel/YYYY-MM-DD_reel_cover.jpg exists on the repo, Instagram gets it as cover_url and
  Facebook gets it as the preferred thumbnail (POST /{video_id}/thumbnails) after the Reel publishes. A cover problem
  never fails or repeats a post: Instagram retries once without the cover, Facebook keeps the auto thumbnail.
  Log lines (1.0.6): one JSON object per line with ts, level, component, run, runner, op, msg (+ slot, result, rc on
  "run finished"). run = TP_RUN_ID, else systemd INVOCATION_ID[:12], else "gh"+GITHUB_RUN_ID, else random. Secrets
  are scrubbed from every line.
  Switches in ticketpost.conf: reel_cover = yes|no (both platforms), reel_fb_cover = yes|no (Facebook only).
Fix as video (1.0.4): the "fix" slot posts daily-fix/YYYY-MM-DD_fix.mp4 as a Reel when it exists (schedule.csv File
  column or the file on the repo), else the _fix.jpg card. Its duplicate guard counts a photo, Reel or video posted
  today as the fix being done, so the card is never posted after the video (or the video after the card). The
  "reel" slot ignores a time-window-only hit inside the fix window (13:45-18:00 ET) so a fix video is not mistaken
  for the 8 PM Reel (a caption match still counts).
Video slots + main-poster mode (1.0.5): news, meme and fix post <date>_<slot>.mp4 as a Reel when it exists (File column
  or the file on the repo), else the jpg card. A slot listed in video_slots WAITS for the mp4 (exit 75, retried by the
  timer) until video_wait_<slot> minutes after the slot time (news 240 = until 10:00 AM, meme 30, fix 0), then falls
  back to the jpg card. Duplicate guard for news/meme/fix counts a photo OR a Reel/video posted today in the slot's
  window. The 8 PM reel window is now 18:00-23:59, so morning/noon videos are never taken for the Reel.
  Cross-runner claim: before posting, a runner writes "POSTING since <time> via <runner>" into the slot's status cells of
  schedule.csv (GitHub Contents API, sha compare-and-swap). Other runners (home box, GitHub Actions) skip a platform
  with a fresh claim (claim_ttl_minutes, default 40) and retry later. A row that already says POSTED counts as posted.
  role = primary (default) or backup (from TP_ROLE, ticketpost.conf "role", or /etc/ticket-post/mode written by the
  installer). A backup runner posts only after it has written its own claim (fails closed if GitHub can't be written).
  slots = news,meme,fix,reel: a slot not listed is switched off on this runner (exit 0, nothing posted).
Uncertain outcomes (1.0.6): the publish call itself (FB photo, Reel finish, video post, IG media_publish) can end
  without a clear answer: a timeout or dropped connection after the request was sent, an HTTP 5xx, Graph error code 1/2,
  an unreadable 200, or a 200 with no post id. That is UNKNOWN, never FAILED and never retried blindly. The runner writes
  "UNKNOWN since <time> via <runner>" into the status cell (blocks every runner, itself included), then each later run
  reconciles with the live duplicate guard: found -> POSTED (live check) in schedule.csv; still not found after
  unknown_review_minutes (default 30) -> NEEDS_REVIEW + one ntfy/Healthchecks alert, and nothing is reposted until David
  runs `ticketpost resolve`. A run that stopped between publish and the state write (crash, kill, reboot) leaves a
  PENDING entry with no outcome; it is treated the same way. Errors before the request reached Meta (DNS, connect,
  rate limit) and errors before the publish call stay safe retries; a clear 4xx refusal stays FAILED (releases the claim).
  Status write-back never overwrites POSTED or another runner's fresh claim (fencing); FAILED only replaces our own
  claim with the same stamp.
Pinned first comment (1.0.8, David's decision 12/18/2026): after a post is CONFIRMED on a platform, the runner that
  owns that post writes the day's "PINNED COMMENT:" block (from the slot's daily txt) as the Page's first comment on
  Facebook and Instagram. David pins it by hand; the Graph API has no pin. Rules:
  - Only on a confirmed post: POSTED by this runner, an UNKNOWN/NEEDS_REVIEW attempt of this runner that the live check
    later found by caption, or `resolve --posted <id>`. Never while UNKNOWN/NEEDS_REVIEW/PENDING. A post found live that
    another runner (or Windsor, or David) made is left to its owner.
  - Once only: before the comments call it lists the post's comments and skips when the Page/account already has a
    comment with the same text (another runner, a retry, the +30/+70/+95 runs or the Action can't double-comment).
    The outcome is kept per platform in local state, so later runs of the same runner don't call again.
  - Never touches the post: a comment problem never changes the slot's exit code, status cell or Healthchecks ping and
    never retries the post. One ntfy alert per platform and day, then it moves on (no automatic comment retry after a
    refusal or an unclear answer; three failed duplicate checks count as a refusal).
  - Page-authored content, not a reply: it never goes through Hermes Replies' approval queue (Hermes skips the Page's
    own comments).
  Switch: pinned_comment = yes|no in ticketpost.conf (or TP_PINNED_COMMENT); default yes. No block in the txt = no comment.
  Needs pages_manage_engagement (Facebook) and instagram_manage_comments (Instagram) on the Page token; `check` lists them.
Episode and recap slots (1.1.0): schedule.csv rows with Slot "Episode" / "Recap", mp4 in <month>/daily-episode/
  (<date>_episode.mp4 / <date>_recap.mp4 or the File column). Both are OFF until listed in `slots`, and a real run posts
  a platform only when its status cell starts "To post" (or RETRY/FAILED/our own claim states): a blank cell means
  someone else still posts it. The row's "Time (ET)" wins (default 09:58 and 18:00); nothing posts before that time.
  Duplicate guard: today's caption match, plus "Episode N" in the caption's first line against the recent videos of
  any date (so an episode posted by hand is found); the recap matches any recap video posted that day. The episode
  caption's first line must contain "Episode N". Facebook gets a normal video post (the Reels API stops at 90 s),
  Instagram a Reel. Other slots never count an episode/recap video as their own post. A backup runner waits until
  30 min after the row time.
News carousel (1.2.0): if daily-news/YYYY-MM-DD_news-carousel.txt exists ("CAROUSEL: N" + FB CAPTION / IG CAPTION
  blocks), the news slot posts daily-news/YYYY-MM-DD_news-1.jpg .. -N.jpg as ONE Facebook multi-photo post and ONE
  Instagram carousel, and ignores that day's news mp4/jpg, row captions and PINNED COMMENT. The 6 AM job is left as it
  is (its video still feeds TikTok). Before posting it waits for that job's <date>_news.txt until carousel_wait_minutes
  after 6:00, so the job's push cannot collide with the status write-back. All-or-nothing per platform: every card must
  be in the repo, and only the last call makes anything public. A File cell naming a numbered card with no carousel
  file posts nothing. Delete the carousel file to get a normal news day.
Post links (1.3.0): after a post, the address Meta returns for it (permalink_url / permalink, never built from an ID)
  is saved in schedule.csv columns "Facebook URL" / "Instagram URL" (added at the end of the header when missing); the
  website turns them into buttons. A later run of any slot that day fills a lookup that failed. `links` fills older rows:
  by the post id in the status cell, else by one post on that date whose caption matches. CHAD vs. DAVID episodes with no
  schedule.csv row get the same columns in youtube.csv. A filled cell is never overwritten; unsure rows stay blank and are
  listed. `links` posts nothing and changes no status cell.
Exit codes: 0 ok (posted or already posted or dry-run), 75 content not ready yet (retry later), 1 failure, 2 usage.
"""
import argparse
import base64
import configparser
import contextlib
import csv
import datetime as dt
import fcntl
import hashlib
import http.client
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

VERSION = "1.3.0"
DEFAULT_CONF = "/etc/ticket-post/ticketpost.conf"
DEFAULTS = {
    "graph_version": "v26.0", "graph_base": "https://graph.facebook.com", "rupload_base": "https://rupload.facebook.com",
    "github_api": "https://api.github.com",
    "page_id": "1514255875100332", "ig_user_id": "17841410511846465",
    "repo": "11001001100001111011011101101100100/ticket-closed-assets", "branch": "main",
    "timezone": "America/New_York", "platforms": "facebook,instagram",
    "state_dir": "/var/lib/ticket-post", "runner": "HermesBox",
    "status_writeback": "yes", "early_minutes": "15", "reel_fb_fallback_video": "yes",
    "reel_cover": "yes", "reel_fb_cover": "yes", "fb_cover_tries": "3", "fb_cover_wait_seconds": "20",
    "ig_poll_seconds": "15", "ig_poll_max_seconds": "600", "fb_reel_poll_max_seconds": "300",
    # 1.0.5
    "slots": "news,meme,fix,reel", "video_slots": "news,meme,fix",
    "video_wait_news": "240", "video_wait_meme": "30", "video_wait_fix": "0",
    "claim": "yes", "claim_ttl_minutes": "40", "role": "",
    # 1.0.6
    "unknown_review_minutes": "30", "publish_timeout_seconds": "120",
    # 1.2.0 news carousel: longest wait (minutes after 6:00) for the 6 AM job's push before posting
    "carousel_wait_minutes": "30",
    # 1.0.8 pinned first comment
    "pinned_comment": "yes", "ig_username": "ticketclosed_itmemes", "comment_timeout_seconds": "60",
}
SLOTS = {
    # key: (CSV Slot name, HH:MM ET, folder, media suffix, txt suffix, kind, (window start, window end) for the time-window guard)
    "news": ("Daily News", "06:00", "daily-news", "_news.jpg", "_news.txt", "photo", ("04:00", "11:00")),
    "meme": ("Photo meme", "12:00", "daily-meme", "_meme.jpg", "_meme.txt", "photo", ("11:00", "13:45")),
    "fix": ("Fix of the Day", "14:00", "daily-fix", "_fix.jpg", "_fix.txt", "photo", ("13:45", "18:00")),
    "reel": ("Reel", "20:00", "daily-reel", "_reel.mp4", "_reel.txt", "reel", ("18:00", "23:59")),
    # 1.1.0: off unless listed in `slots`; the schedule.csv "Time (ET)" overrides these times
    "episode": ("Episode", "09:58", "daily-episode", "_episode.mp4", "_episode.txt", "reel", ("09:30", "11:55")),
    "recap": ("Recap", "18:00", "daily-episode", "_recap.mp4", "_recap.txt", "reel", ("17:30", "23:59")),
}
CAROUSEL_SLOTS = ("news",)       # 1.2.0: slots that may carry a <date>_<slot>-carousel.txt
CAROUSEL_MAX = 10                # Instagram and Facebook multi-image posts: 2 to 10 cards
CAROUSEL_LINE = re.compile(r"^CAROUSEL:[ \t]*(\d{1,2})[ \t]*$", re.M)
NUMBERED_CARD = re.compile(r"_(?:news|meme|fix|reel)-\d{1,2}\.jpe?g$", re.I)
HANDOFF = ("episode", "recap")   # posted by the boxes only for rows whose status cell hands them over
HANDOFF_OK = ("TO POST", "RETRY", "FAILED", "POSTING", "UNKNOWN", "NEEDS_REVIEW", "POSTED")
EPISODE_NO = re.compile(r"\bepisode\s*#?\s*(\d{1,4})\b")
PLATFORMS = ("facebook", "instagram")
STATUS_COL = {"facebook": "Facebook status", "instagram": "Instagram status"}
CAPTION_COL = {"facebook": "Facebook caption", "instagram": "Instagram caption"}
URL_COL = {"facebook": "Facebook URL", "instagram": "Instagram URL"}   # 1.3.0: public post addresses
LINKS_FROM = "2026/12-December"   # 1.3.0: the website starts here
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
MAX_JPEG = 8 * 1024 * 1024
MAX_MP4 = 300 * 1024 * 1024
EXIT_OK, EXIT_FAIL, EXIT_USAGE, EXIT_NOT_READY = 0, 1, 2, 75
SECRET_ENV = ("FB_PAGE_TOKEN", "GH_STATUS_TOKEN", "FB_NTFY_TOKEN")


# ------------------------------------------------------------------ logging (structured, secret-scrubbed)
def scrub(text):
    s = str(text)
    for k in SECRET_ENV:
        v = os.environ.get(k, "")
        if len(v) >= 8:
            s = s.replace(v, "[redacted]")
    s = re.sub(r"(access_token=)[^&\s]+", r"\1[redacted]", s)
    s = re.sub(r"\bEA[A-Za-z0-9]{30,}\b", "[redacted]", s)        # Meta token shape
    s = re.sub(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b", "[redacted]", s)  # GitHub token shape
    s = re.sub(r"github_pat_[A-Za-z0-9_]{20,}", "[redacted]", s)
    s = re.sub(r"https://hc-ping\.com/[^\s\"']+", "https://hc-ping.com/[redacted]", s)
    return s


# 1.0.6 (Phase 2 C1): every log line carries component, run (correlation id for one invocation), runner and op.
LOGCTX = {"component": "ticketpost"}
RESULT = {EXIT_OK: "ok", EXIT_FAIL: "fail", EXIT_USAGE: "usage", EXIT_NOT_READY: "retry_later"}


def log(level, msg, **kv):
    rec = {"ts": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "level": level, **LOGCTX,
           "msg": scrub(msg)}
    rec.update({k: scrub(v) if isinstance(v, str) else v for k, v in kv.items()})
    print(json.dumps(rec, ensure_ascii=False), file=sys.stderr if level in ("warn", "error") else sys.stdout, flush=True)


# ------------------------------------------------------------------ config
class Cfg:
    def __init__(self, path, dry=False):
        cp = configparser.ConfigParser()
        if path and os.path.exists(path):
            cp.read(path)
        self.v = dict(DEFAULTS)
        if cp.has_section("ticketpost"):
            self.v.update({k: v.strip() for k, v in cp["ticketpost"].items()})
        for env, key in (("TP_STATE_DIR", "state_dir"), ("TP_RUNNER", "runner"), ("TP_GRAPH_BASE", "graph_base"),
                         ("TP_RUPLOAD_BASE", "rupload_base"), ("TP_GITHUB_API", "github_api"), ("TP_PLATFORMS", "platforms"),
                         ("TP_STATUS_WRITEBACK", "status_writeback"), ("TP_RAW_BASE", "raw_base"),
                         ("TP_ROLE", "role"), ("TP_SLOTS", "slots"), ("TP_PINNED_COMMENT", "pinned_comment")):
            if os.environ.get(env):
                self.v[key] = os.environ[env]
        if not self.v.get("role"):
            # 1.0.5: the installer writes /etc/ticket-post/mode (backup|primary) next to ticketpost.conf
            with contextlib.suppress(OSError, TypeError):
                with open(os.path.join(os.path.dirname(path or ""), "mode"), encoding="ascii") as fh:
                    self.v["role"] = fh.read(20).strip()
        self.v["role"] = self.v["role"].strip().lower() if self.v.get("role", "").strip().lower() in ("primary", "backup") else "primary"
        self.dry = dry
        self.tz = ZoneInfo(self.v["timezone"])
        self.token = os.environ.get("FB_PAGE_TOKEN", "")
        self.gh_token = os.environ.get("GH_STATUS_TOKEN", "")
        sd = self.v["state_dir"]
        self.state_path = os.path.join(sd, "state.json")
        self.status_path = os.path.join(sd, "status.json")
        self.lock_path = os.path.join(sd, ".lock")

    def i(self, k):
        return int(self.v[k])

    def yes(self, k):
        return self.v.get(k, "").strip().lower() in ("1", "yes", "true", "on")

    def listed(self, k):
        return [x.strip().lower() for x in self.v.get(k, "").split(",") if x.strip()]

    def platforms(self):
        return [p for p in (x.strip().lower() for x in self.v["platforms"].split(",")) if p in PLATFORMS]

    def raw_url(self, path):
        base = self.v.get("raw_base") or f"https://raw.githubusercontent.com/{self.v['repo']}/{self.v['branch']}"
        return f"{base.rstrip('/')}/{urllib.parse.quote(path)}"

    def now(self):
        fake = os.environ.get("TP_FAKE_NOW")  # tests only: ISO time, e.g. 2026-12-07T12:01:00
        if fake:
            return dt.datetime.fromisoformat(fake).replace(tzinfo=self.tz)
        return dt.datetime.now(self.tz)


def month_dir(day):
    return f"{day.year}/{day.month:02d}-{MONTHS[day.month - 1]}"


def slot_dt(cfg, day, hhmm):
    h, m = (int(x) for x in hhmm.split(":"))
    return dt.datetime(day.year, day.month, day.day, h, m, tzinfo=cfg.tz)


# ------------------------------------------------------------------ HTTP helpers (token never in logs)
class ApiError(Exception):
    def __init__(self, http, code, sub, msg, transient=False, outcome=None, publish_step=False):
        super().__init__(msg)
        self.http, self.code, self.sub, self.msg, self.transient = http, code, sub, msg, transient
        # 1.0.6 outcome: "refused" (clear no), "not_sent" (never reached Meta / rate limited: safe to retry),
        # "unknown" (the request may have been carried out). publish_step = raised by the call that makes a post public.
        self.outcome, self.publish_step = outcome, publish_step

    def __str__(self):
        return scrub(f"http={self.http} code={self.code} sub={self.sub} {self.msg}")

    @property
    def auth(self):
        return self.code in (10, 190, 200) or self.http in (401, 403) and self.code not in (4, 17, 32, 613)


def http_json(verb, url, params=None, headers=None, body=None, timeout=60):
    hdr = {"User-Agent": f"ticketpost/{VERSION}"}
    hdr.update(headers or {})
    data = None
    if verb == "GET" and params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    elif body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        hdr.setdefault("Content-Type", "application/json")
    elif params is not None:
        data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=data, method=verb, headers=hdr)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8")
            try:
                return json.loads(raw) if raw.strip() else {}
            except ValueError:
                raise ApiError(r.status, None, None, "unreadable response body", transient=True, outcome="unknown") from None
    except urllib.error.HTTPError as e:
        err = {}
        with contextlib.suppress(Exception):
            j = json.loads(e.read().decode("utf-8"))
            err = j.get("error", j) if isinstance(j, dict) else {}
        if not isinstance(err, dict):
            err = {"message": str(err)}
        code = err.get("code")
        if code in (4, 17, 32, 613):
            outcome = "not_sent"      # rate limited: Meta refused before doing anything
        elif e.code >= 500 or code in (1, 2) or err.get("is_transient") is True:
            outcome = "unknown"       # server-side trouble: the action may or may not have happened
        else:
            outcome = "refused"
        raise ApiError(e.code, code, err.get("error_subcode"), str(err.get("message", "HTTP error"))[:300],
                       transient=e.code >= 500 or err.get("is_transient") is True or code in (1, 2, 4, 17, 32, 613),
                       outcome=outcome)
    except urllib.error.URLError as e:
        # raised while connecting / sending (DNS, refused, TLS, connect timeout): the request never got an answer
        # path, so Meta did not act on it
        raise ApiError(0, None, None, f"network error before the request was answered: {e.__class__.__name__}",
                       transient=True, outcome="not_sent")
    except (TimeoutError, OSError, http.client.HTTPException) as e:
        # raised while waiting for / reading the answer (read timeout, dropped connection, cut-off body):
        # the request was sent and may have been carried out
        raise ApiError(0, None, None, f"no clear answer after the request was sent: {e.__class__.__name__}",
                       transient=True, outcome="unknown")


def graph(cfg, verb, path, params=None, retries=2, timeout=60):
    url = f"{cfg.v['graph_base'].rstrip('/')}/{cfg.v['graph_version']}/{path.lstrip('/')}"
    p = dict(params or {})
    p["access_token"] = cfg.token
    attempt = 0
    while True:
        try:
            return http_json(verb, url, params=p, timeout=timeout)
        except ApiError as e:
            # Only GETs are retried automatically: a retried POST could double-post.
            if verb == "GET" and e.transient and attempt < retries:
                attempt += 1
                time.sleep(3 * attempt)
                continue
            raise


def head(url, timeout=30, retries=1):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": f"ticketpost/{VERSION}"})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.headers.get("Content-Type", ""), int(r.headers.get("Content-Length") or 0)
        except urllib.error.HTTPError as e:
            if e.code >= 500 and attempt < retries:
                time.sleep(3)
                continue
            return e.code, "", 0
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt < retries:   # 1.0.6 (12/18): one retry on a network error, HEAD is safe to repeat
                time.sleep(3)
                continue
            return 0, "", 0


# ------------------------------------------------------------------ GitHub (schedule.csv + txt read, status write-back)
def gh_headers(cfg):
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if cfg.gh_token:
        h["Authorization"] = "Bearer " + cfg.gh_token
    return h


def gh_get_file(cfg, path):
    """Returns (bytes, sha) or (None, None) if missing. Uses the API (fresh) not the raw CDN (cached ~5 min)."""
    url = f"{cfg.v['github_api'].rstrip('/')}/repos/{cfg.v['repo']}/contents/{urllib.parse.quote(path)}"
    for attempt in range(3):
        try:
            j = http_json("GET", url, params={"ref": cfg.v["branch"]}, headers=gh_headers(cfg), timeout=30)
            break
        except ApiError as e:
            if e.http == 404:
                return None, None
            # 1.0.6 (12/18): a read is safe to repeat; one network blip should not fail the slot (Dec 17 Reel alert)
            if e.transient and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            raise
    content = j.get("content")
    if content is None or j.get("encoding") != "base64":
        # Files over 1 MB come back without content: fetch raw.
        raw = urllib.request.urlopen(urllib.request.Request(
            j.get("download_url") or cfg.raw_url(path), headers={"User-Agent": f"ticketpost/{VERSION}"}), timeout=30).read()
        return raw, j.get("sha")
    return base64.b64decode(content), j.get("sha")


def gh_put_file(cfg, path, data, sha, message):
    url = f"{cfg.v['github_api'].rstrip('/')}/repos/{cfg.v['repo']}/contents/{urllib.parse.quote(path)}"
    body = {"message": message, "content": base64.b64encode(data).decode(), "sha": sha, "branch": cfg.v["branch"]}
    return http_json("PUT", url, headers=gh_headers(cfg), body=body, timeout=60)


def parse_csv(data):
    text = data.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text, newline="")))
    return rows


def dump_csv(rows, bom=True):
    out = io.StringIO(newline="")
    csv.writer(out).writerows(rows)  # default dialect = what the repo files were written with (byte-identical round trip)
    return (("﻿" if bom else "") + out.getvalue()).encode("utf-8")


def find_row(rows, day, slot):
    hdr = rows[0]
    idx = {h.strip(): i for i, h in enumerate(hdr)}
    want_date, want_slot = day.isoformat(), SLOTS[slot][0]
    for n, r in enumerate(rows[1:], start=1):
        if len(r) > idx.get("Slot", 99) and r[idx["Date"]].strip() == want_date and r[idx["Slot"]].strip() == want_slot:
            return n, {h: (r[i] if i < len(r) else "") for h, i in idx.items()}, idx
    return None, None, idx


def row_hhmm(text, default):
    """'9:58 AM', '6 PM', '18:00' -> 'HH:MM' (24 h); anything else -> default."""
    m = re.match(r"^(\d{1,2})(?::(\d{2}))?\s*([AP]M)?(?:\s*ET)?$", (text or "").strip().upper().replace(".", ""))
    if not m or (m.group(2) is None and not m.group(3)):
        return default
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap:
        if not 1 <= h <= 12:
            return default
        h = h % 12 + (12 if ap == "PM" else 0)
    return f"{h:02d}:{mi:02d}" if h <= 23 and mi <= 59 else default


def handoff_info(cfg, slot, day):
    """(schedule.csv row or None, 'HH:MM') for an episode/recap slot. Raises ApiError."""
    data, _ = gh_get_file(cfg, f"{month_dir(day)}/schedule.csv")
    row = find_row(parse_csv(data), day, slot)[1] if data else None
    return row, row_hhmm((row or {}).get("Time (ET)", ""), SLOTS[slot][1])


def window_end(cfg, day, slot, hhmm):
    end = slot_dt(cfg, day, SLOTS[slot][6][1])
    if slot in HANDOFF:   # a later row time moves the end with it
        end = max(end, min(slot_dt(cfg, day, hhmm) + dt.timedelta(hours=2), slot_dt(cfg, day, "23:59")))
    return end


def handoff_mark(text):
    """('episode', 'N') / ('recap', '') when the first line says so, else None."""
    lines = (text or "").strip().splitlines()
    first = lines[0][:80].lower() if lines else ""
    if "recap" in first:
        return ("recap", "") if ("chad" in first or "episode" in first) else None
    m = EPISODE_NO.search(first)
    return ("episode", str(int(m.group(1)))) if m else None


def other_captions(rows, day, platform):
    """Captions of today's episode/recap rows, so another slot's time-window guard can ignore those videos."""
    out = []
    for s in HANDOFF:
        row = find_row(rows, day, s)[1] if rows else None
        if row and row.get(CAPTION_COL[platform], "").strip():
            out.append(row[CAPTION_COL[platform]])
    return out


def parse_txt_captions(text):
    """Fallback captions from the daily txt: 'FB CAPTION:' / 'FACEBOOK CAPTION:' and 'IG CAPTION:' / 'INSTAGRAM CAPTION:'."""
    caps = {}
    pat = re.compile(r"^(FB|FACEBOOK|IG|INSTAGRAM) CAPTION:\s*$", re.M)
    stops = re.compile(r"^(?:[A-Z][A-Z /]{2,40}):", re.M)
    marks = list(pat.finditer(text))
    for k, m in enumerate(marks):
        end = marks[k + 1].start() if k + 1 < len(marks) else len(text)
        chunk = text[m.end():end]
        s = stops.search(chunk)
        if s:
            chunk = chunk[:s.start()]
        plat = "facebook" if m.group(1) in ("FB", "FACEBOOK") else "instagram"
        caps[plat] = chunk.strip()
    return caps


class Content:
    def __init__(self, slot, day, path, url, captions, row_n, sha, rows, idx, csv_path, row=None):
        self.cover_notes = {}
        self.row = row or {}
        self.slot, self.day, self.path, self.url, self.captions = slot, day, path, url, captions
        self.row_n, self.sha, self.rows, self.idx, self.csv_path = row_n, sha, rows, idx, csv_path
        # 1.0.4: what is actually posted (the fix slot can be a photo card or a video Reel)
        self.kind = "reel" if path.lower().endswith(".mp4") else SLOTS[slot][5]
        self.cards, self.txt_path = [], None   # 1.2.0 carousel


class NotReady(Exception):
    pass


def load_content(cfg, slot, day, quiet=False):   # 1.0.7: quiet = read-only caller (status), no "posting" log
    name, _, folder, msuf, tsuf, _, _ = SLOTS[slot]
    csv_path = f"{month_dir(day)}/schedule.csv"
    data, sha = gh_get_file(cfg, csv_path)
    if data is None:
        raise NotReady(f"{csv_path} not found")
    rows = parse_csv(data)
    row_n, row, idx = find_row(rows, day, slot)
    if slot in CAROUSEL_SLOTS:
        man_path = f"{month_dir(day)}/{folder}/{day.isoformat()}_{slot}-carousel.txt"
        man, _ = gh_get_file(cfg, man_path)   # a read error raises: nothing is posted on a guess
        if man is not None:
            return carousel_content(cfg, slot, day, man_path, man, row_n, sha, rows, idx, csv_path, row)
    default_path = f"{month_dir(day)}/{folder}/{day.isoformat()}{msuf}"
    path = default_path
    caps = {}
    if row:
        f = row.get("File", "").strip()
        if f.lower().endswith((".jpg", ".jpeg", ".mp4")) and "/" in f:
            path = f
        for p in PLATFORMS:
            caps[p] = row.get(CAPTION_COL[p], "").strip()
    if not all(caps.get(p) for p in cfg.platforms()):
        txt, _ = gh_get_file(cfg, f"{month_dir(day)}/{folder}/{day.isoformat()}{tsuf}")
        if txt:
            tc = parse_txt_captions(txt.decode("utf-8", "replace"))
            for p in PLATFORMS:
                caps[p] = caps.get(p) or tc.get(p, "")
    missing = [p for p in cfg.platforms() if not caps.get(p)]
    if missing:
        raise NotReady(f"no caption yet for {','.join(missing)} ({name} {day})")
    if slot in cfg.listed("video_slots") and slot != "reel" and not path.lower().endswith(".mp4"):
        # 1.0.4 (fix) / 1.0.5 (news, meme): a video next to the card wins even if schedule.csv still names the jpg.
        vid = f"{month_dir(day)}/{folder}/{day.isoformat()}_{slot}.mp4"
        if head(cfg.raw_url(vid))[0] == 200:
            if not quiet:
                log("info", f"{slot} video found, posting it as a Reel instead of the card", path=vid)
            path = vid
        else:
            wait = int(cfg.v.get(f"video_wait_{slot}", "0") or 0)
            until = slot_dt(cfg, day, SLOTS[slot][1]) + dt.timedelta(minutes=wait)
            if wait > 0 and cfg.now() < until:
                raise NotReady(f"waiting for {vid} until {until.strftime('%H:%M')} ET, then the card is posted")
            if wait > 0:
                log("warn", f"{slot} video still missing after {wait} min: posting the card instead", path=path)
    if path.startswith("/") or ".." in path:
        raise ValueError("unsafe media path in schedule.csv")
    if NUMBERED_CARD.search(path):
        raise ValueError(f"schedule.csv names one carousel card ({path}) and there is no carousel file: "
                         f"a card is never posted alone")
    if slot in HANDOFF and not path.lower().endswith(".mp4"):
        raise ValueError(f"{name} needs an .mp4, schedule.csv names {path}")
    return Content(slot, day, path, cfg.raw_url(path), caps, row_n, sha, rows, idx, csv_path, row)


def carousel_content(cfg, slot, day, man_path, man, row_n, sha, rows, idx, csv_path, row):
    """1.2.0: the day is a carousel day. Anything wrong with the carousel file posts nothing."""
    text = man.decode("utf-8-sig", "replace").replace("\r\n", "\n")
    m = CAROUSEL_LINE.search(text)
    n = int(m.group(1)) if m else 0
    if not 2 <= n <= CAROUSEL_MAX:
        raise ValueError(f"{man_path} needs a line 'CAROUSEL: N' with N from 2 to {CAROUSEL_MAX}")
    caps = parse_txt_captions(text)
    missing = [p for p in cfg.platforms() if not caps.get(p)]
    if missing:
        raise ValueError(f"{man_path} has no caption for {','.join(missing)}")
    folder = SLOTS[slot][2]
    cards = [f"{month_dir(day)}/{folder}/{day.isoformat()}_{slot}-{i}.jpg" for i in range(1, n + 1)]
    c = Content(slot, day, cards[0], cfg.raw_url(cards[0]), caps, row_n, sha, rows, idx, csv_path, row)
    c.kind, c.cards, c.txt_path = "carousel", cards, man_path
    return c


def wait_for_daily_build(cfg, c):
    """1.2.0: hold the carousel until the 6 AM job has pushed (it rewrites the same schedule.csv row), at most
    carousel_wait_minutes after the slot time."""
    until = slot_dt(cfg, c.day, SLOTS[c.slot][1]) + dt.timedelta(minutes=cfg.i("carousel_wait_minutes"))
    if cfg.now() >= until:
        return
    folder, tsuf = SLOTS[c.slot][2], SLOTS[c.slot][4]
    built, _ = gh_get_file(cfg, f"{month_dir(c.day)}/{folder}/{c.day.isoformat()}{tsuf}")
    if built is None:
        raise NotReady(f"carousel ready; waiting for the 6 AM job's push until {until.strftime('%H:%M')} ET")


def check_media(cfg, c):
    if c.kind == "carousel":   # 1.2.0: every card must be there before anything is uploaded
        total = 0
        for card in c.cards:
            status, ctype, size = head(cfg.raw_url(card))
            if status == 404:
                raise NotReady(f"carousel card not in repo yet: {card}")
            if status != 200:
                raise ApiError(status, None, None, f"card URL check failed (HTTP {status}): {card}", transient=True)
            if "jpeg" not in ctype and "octet-stream" not in ctype:
                raise ValueError(f"not a JPEG: {card} ({ctype})")
            if size and size > MAX_JPEG:
                raise ValueError(f"JPEG over 8 MB: {card} ({size} bytes)")
            total += size
        return total
    status, ctype, size = head(c.url)
    kind = c.kind
    if status == 404:
        raise NotReady(f"media not in repo yet: {c.path}")
    if status != 200:
        raise ApiError(status, None, None, f"media URL check failed (HTTP {status})", transient=True)
    if kind == "photo":
        # raw.githubusercontent serves image/jpeg for .jpg
        if "jpeg" not in ctype and not c.path.lower().endswith((".jpg", ".jpeg")):
            raise ValueError(f"not a JPEG: {ctype}")
        if size and size > MAX_JPEG:
            raise ValueError(f"JPEG over 8 MB ({size} bytes)")
    elif size and size > MAX_MP4:
        raise ValueError(f"MP4 too large ({size} bytes)")
    return size


def check_caption(platform, text):
    problems = []
    if platform == "instagram":
        if len(text) > 2200:
            problems.append("over 2200 characters")
        if text.count("#") > 30:
            problems.append("more than 30 hashtags")
    if len(text) > 60000:
        problems.append("too long")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text):
        problems.append("control characters")
    return problems


# ------------------------------------------------------------------ state (local duplicate guard)
@contextlib.contextmanager
def locked(cfg):
    os.makedirs(cfg.v["state_dir"], exist_ok=True)
    with open(cfg.lock_path, "a+") as fh:
        for _ in range(120):
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                time.sleep(5)
        else:
            raise RuntimeError("another ticketpost run holds the lock for 10 minutes")
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def load_state(cfg):
    try:
        with open(cfg.state_path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_state(cfg, st):
    if cfg.dry:
        return
    # keep 45 days
    cutoff = (cfg.now().date() - dt.timedelta(days=45)).isoformat()
    st = {k: v for k, v in st.items() if k >= cutoff}
    tmp = cfg.state_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(st, fh, indent=1, sort_keys=True)
    os.replace(tmp, cfg.state_path)
    os.chmod(cfg.state_path, 0o640)


def write_status(cfg, st, extra=None):
    """Public-safe summary (no captions, no secrets) for `ticketpost status`, claudeops and other tools."""
    if cfg.dry and not extra:
        return
    today = cfg.now().date().isoformat()
    out = {"updated": cfg.now().isoformat(timespec="seconds"), "runner": cfg.v["runner"], "version": VERSION,
           "today": today, "slots": st.get(today, {})}
    if extra:
        out["last_run"] = extra
    with contextlib.suppress(OSError):
        tmp = cfg.status_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=1, sort_keys=True)
        os.replace(tmp, cfg.status_path)
        os.chmod(cfg.status_path, 0o644)


# ------------------------------------------------------------------ remote duplicate guard (Graph)
def norm(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())[:120]


def caption_match(a, b):
    na, nb = norm(a), norm(b)
    if len(na) < 20 or len(nb) < 20:
        return False
    n = min(len(na), len(nb), 120)
    return na[:n] == nb[:n]


def parse_ts(s):
    s = s.replace("Z", "+00:00")
    if re.search(r"[+-]\d{4}$", s):
        s = s[:-2] + ":" + s[-2:]
    return dt.datetime.fromisoformat(s)


def cell_time(cfg, s):
    """Time from a status cell or state entry; a hand-typed time with no offset is read as local (cfg timezone)."""
    t = parse_ts(s)
    return t if t.tzinfo else t.replace(tzinfo=cfg.tz)


def in_window(cfg, when, day, slot):
    loc = when.astimezone(cfg.tz)
    if loc.date() != day:
        return False
    a, b = SLOTS[slot][6]
    return slot_dt(cfg, day, a) <= loc <= slot_dt(cfg, day, b)


def recent_videos(cfg, platform):
    """(id, caption, created) of the latest videos/Reels on the platform, any date."""
    if platform == "facebook":
        for edge, extra in (("video_reels", {}), ("videos", {"type": "uploaded"})):
            params = {"fields": "id,description,created_time", "limit": 50, **extra}
            for it in graph(cfg, "GET", f"{cfg.v['page_id']}/{edge}", params).get("data", []):
                yield it.get("id"), it.get("description", ""), parse_ts(it.get("created_time", "1970-01-01T00:00:00+0000"))
    else:
        for it in graph(cfg, "GET", f"{cfg.v['ig_user_id']}/media",
                        {"fields": "id,caption,timestamp,media_type,media_product_type", "limit": 50}).get("data", []):
            if it.get("media_product_type") == "REELS" or it.get("media_type") == "VIDEO":
                yield it.get("id"), it.get("caption", ""), parse_ts(it.get("timestamp", "1970-01-01T00:00:00+0000"))


def find_handoff(cfg, platform, slot, day, caption):
    want = ("recap", "") if slot == "recap" else handoff_mark(caption)
    by_mark = None
    for pid, text, when in recent_videos(cfg, platform):
        today = when.astimezone(cfg.tz).date() == day
        if today and caption_match(text, caption):
            return pid, "caption"
        if want and not by_mark and handoff_mark(text) == want and (slot == "episode" or today):
            by_mark = pid
    if by_mark:
        return by_mark, "episode-number" if slot == "episode" else "recap-today"
    return None, None


def remote_find(cfg, platform, slot, day, caption, others=(), carousel=False):
    """Return (id, how) if today's post for this slot is already on the platform, else (None, None). Raises on API errors
    (callers fail CLOSED: no post when we cannot check).
    1.0.4/1.0.5: news, meme and fix count BOTH kinds (card photo or video Reel), so the card is never posted after the
    video (or the other way round).
    The reel slot ignores a time-window-only hit inside the fix window, where a fix video now can sit.
    1.1.0: episode/recap use find_handoff; the other slots ignore time-window-only hits on episode/recap videos
    (marked in the first line, or matching today's row captions in `others`)."""
    if slot in HANDOFF:
        return find_handoff(cfg, platform, slot, day, caption)

    def is_handoff(text):
        return handoff_mark(text) is not None or any(caption_match(text, o) for o in others)

    kinds = ("photo", "reel") if slot in ("news", "meme", "fix") else (SLOTS[slot][5],)
    fix_a, fix_b = SLOTS["fix"][6]

    def window_ok(when):
        if not in_window(cfg, when, day, slot):
            return False
        if slot == "reel" and slot_dt(cfg, day, fix_a) <= when.astimezone(cfg.tz) <= slot_dt(cfg, day, fix_b):
            return False
        return True

    window_hit = None
    if platform == "facebook":
        items = []   # (item, text_key, id_key)
        if carousel:
            # 1.2.0: a multi-photo post is one feed post. Only published posts are read, so cards left unpublished
            # by a failed attempt never look like "already posted".
            for it in graph(cfg, "GET", f"{cfg.v['page_id']}/published_posts",
                            {"fields": "id,message,created_time,attachments{media_type}", "limit": 15}).get("data", []):
                when = parse_ts(it.get("created_time", "1970-01-01T00:00:00+0000"))
                if when.astimezone(cfg.tz).date() != day:
                    continue
                if caption_match(it.get("message", ""), caption):
                    return it.get("id"), "caption"
                media = [a.get("media_type") for a in (it.get("attachments") or {}).get("data", [])]
                if (set(media) & {"photo", "album", "video"} and window_ok(when) and not window_hit
                        and not is_handoff(it.get("message", ""))):
                    window_hit = it.get("id")
        if "photo" in kinds and not carousel:
            items += [(it, "name", "page_story_id") for it in graph(cfg, "GET", f"{cfg.v['page_id']}/photos",
                      {"type": "uploaded", "fields": "id,name,created_time,page_story_id", "limit": 30}).get("data", [])]
        if "reel" in kinds:
            # Reels AND normal videos (a fallback video post from Windsor or the box counts as today's Reel).
            items += [(it, "description", "id") for it in graph(cfg, "GET", f"{cfg.v['page_id']}/video_reels",
                      {"fields": "id,description,created_time", "limit": 15}).get("data", [])]
            items += [(it, "description", "id") for it in graph(cfg, "GET", f"{cfg.v['page_id']}/videos",
                      {"type": "uploaded", "fields": "id,description,created_time", "limit": 15}).get("data", [])]
        for it, text_key, id_key in items:
            when = parse_ts(it.get("created_time", "1970-01-01T00:00:00+0000"))
            if when.astimezone(cfg.tz).date() != day:
                continue
            pid = it.get(id_key) or it.get("id")
            if caption_match(it.get(text_key, ""), caption):
                return pid, "caption"
            if window_ok(when) and not window_hit and not is_handoff(it.get(text_key, "")):
                window_hit = pid
    else:
        items = graph(cfg, "GET", f"{cfg.v['ig_user_id']}/media",
                      {"fields": "id,caption,timestamp,media_type,media_product_type", "limit": 30}).get("data", [])
        for it in items:
            is_reel = it.get("media_product_type") == "REELS" or it.get("media_type") == "VIDEO"
            is_photo = not is_reel and it.get("media_type") in ("IMAGE", "CAROUSEL_ALBUM", None)
            if not ((is_reel and "reel" in kinds) or (is_photo and "photo" in kinds)):
                continue
            when = parse_ts(it.get("timestamp", "1970-01-01T00:00:00+0000"))
            if when.astimezone(cfg.tz).date() != day:
                continue
            if caption_match(it.get("caption", ""), caption):
                return it.get("id"), "caption"
            if window_ok(when) and not window_hit and not is_handoff(it.get("caption", "")):
                window_hit = it.get("id")
    if window_hit:
        return window_hit, "time-window"   # same type posted in this slot's window today: treat as posted (fail safe)
    return None, None


# ------------------------------------------------------------------ publishing
def publish_call(cfg, path, params, ok, timeout=None):
    """1.0.6: the ONE Graph POST that makes a post public. Any error from it is marked publish_step, and a 200 that does
    not confirm the post is UNKNOWN (never FAILED: the post may be live)."""
    try:
        r = graph(cfg, "POST", path, params, timeout=timeout or cfg.i("publish_timeout_seconds"))
    except ApiError as e:
        e.publish_step = True
        raise
    if not ok(r):
        raise ApiError(200, None, None, f"publish answer did not confirm the post ({path.rsplit('/', 1)[-1]})",
                       transient=True, outcome="unknown", publish_step=True)
    return r


def is_uncertain(e):
    """True when a failed publish call may still have made the post public."""
    return getattr(e, "publish_step", False) and getattr(e, "outcome", None) not in ("refused", "not_sent")


def fb_photo(cfg, c):
    r = publish_call(cfg, f"{cfg.v['page_id']}/photos",
                     {"url": c.url, "caption": c.captions["facebook"], "published": "true"},
                     ok=lambda r: r.get("post_id") or r.get("id"))
    return r.get("post_id") or r.get("id")


def fb_reel(cfg, c):
    try:
        start = graph(cfg, "POST", f"{cfg.v['page_id']}/video_reels", {"upload_phase": "start"})
    except ApiError as e:
        e.phase = "start"   # refused before anything was uploaded: safe to fall back
        raise
    vid = start.get("video_id")
    if not vid:
        raise ApiError(0, None, None, "reel start returned no video_id")
    up_url = f"{cfg.v['rupload_base'].rstrip('/')}/video-upload/{cfg.v['graph_version']}/{vid}"
    up = http_json("POST", up_url, headers={"Authorization": "OAuth " + cfg.token, "file_url": c.url}, body=b"",
                   timeout=180)
    if not up.get("success", True):
        raise ApiError(0, None, None, "reel upload not accepted")
    # wait for the upload/processing to be ready (doc: optional, but publishing too early fails)
    deadline = time.time() + cfg.i("fb_reel_poll_max_seconds")
    while time.time() < deadline:
        s = graph(cfg, "GET", vid, {"fields": "status"}).get("status", {})
        vs = s.get("video_status", "")
        if vs in ("upload_failed", "error", "expired"):
            raise ApiError(0, None, None, f"reel upload status {vs}")
        up_phase = (s.get("uploading_phase") or {}).get("status", "")
        if vs in ("ready", "upload_complete", "processing") or up_phase == "complete":
            break
        time.sleep(10)
    c.fb_video_id = vid
    fin = publish_call(cfg, f"{cfg.v['page_id']}/video_reels",
                       {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                        "description": c.captions["facebook"]},
                       ok=lambda r: r.get("success", False) or r.get("post_id"))
    return fin.get("post_id") or vid


def fb_video_fallback(cfg, c):
    r = publish_call(cfg, f"{cfg.v['page_id']}/videos",
                     {"file_url": c.url, "description": c.captions["facebook"], "published": "true"},
                     ok=lambda r: r.get("id"), timeout=cfg.i("publish_timeout_seconds") * 5 // 2)
    c.fb_video_id = r.get("id")
    return r.get("id")


def ig_wait(cfg, container):
    """Poll an Instagram media container until it is FINISHED (raises otherwise)."""
    deadline = time.time() + cfg.i("ig_poll_max_seconds")
    status = ""
    while time.time() < deadline:
        status = graph(cfg, "GET", container, {"fields": "status_code"}).get("status_code", "")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise ApiError(0, None, None, f"instagram container {status}")
        time.sleep(cfg.i("ig_poll_seconds"))
    raise ApiError(0, None, None, f"instagram container not ready in time ({status or 'no status'})", transient=True)


# ------------------------------------------------------------------ 1.2.0 carousel publishing
def fb_carousel(cfg, c):
    """Upload every card UNPUBLISHED, then one feed post attaches them all. Nothing is public before that last call;
    Meta drops unused unpublished photos by itself after about 24 hours."""
    ids = []
    for n, card in enumerate(c.cards, 1):
        r = graph(cfg, "POST", f"{cfg.v['page_id']}/photos", {"url": cfg.raw_url(card), "published": "false"},
                  timeout=cfg.i("publish_timeout_seconds"))
        if not r.get("id"):
            raise ApiError(0, None, None, f"card {n} upload returned no id", transient=True)
        ids.append(r["id"])
    params = {"message": c.captions["facebook"]}
    for i, pid in enumerate(ids):
        params[f"attached_media[{i}]"] = json.dumps({"media_fbid": pid})
    r = publish_call(cfg, f"{cfg.v['page_id']}/feed", params, ok=lambda r: r.get("id"))
    return r.get("id")


def ig_container_retry(cfg, params, what):
    """Create one (not public) Instagram container; retried because Meta's fetch from GitHub can time out."""
    for attempt in range(3):
        try:
            cid = graph(cfg, "POST", f"{cfg.v['ig_user_id']}/media", params, timeout=120).get("id")
            if not cid:
                raise ApiError(0, None, None, f"no container id ({what})", transient=True)
            return cid
        except ApiError as e:
            if e.auth or attempt == 2:
                raise
            log("warn", f"instagram container create failed ({what}), retrying", error=str(e), attempt=attempt + 1)
            time.sleep(cfg.i("ig_poll_seconds") * (attempt + 1))


def ig_carousel(cfg, c):
    """One child container per card, one CAROUSEL container, then the single media_publish."""
    kids = []
    for n, card in enumerate(c.cards, 1):
        kid = ig_container_retry(cfg, {"image_url": cfg.raw_url(card), "is_carousel_item": "true"}, f"card {n}")
        ig_wait(cfg, kid)
        kids.append(kid)
    parent = ig_container_retry(cfg, {"media_type": "CAROUSEL", "children": ",".join(kids),
                                      "caption": c.captions["instagram"]}, "carousel")
    ig_wait(cfg, parent)
    r = publish_call(cfg, f"{cfg.v['ig_user_id']}/media_publish", {"creation_id": parent}, ok=lambda r: r.get("id"))
    return r.get("id")


def public_link(platform, url):
    """An address as Meta returned it -> full https address on that platform's own site, or ''."""
    url = str(url or "").strip()
    host = {"facebook": "facebook.com", "instagram": "instagram.com"}[platform]
    if platform == "facebook" and url.startswith("/") and not url.startswith("//"):
        url = "https://www.facebook.com" + url   # videos and Reels come back as a path on facebook.com
    return url if re.fullmatch(r"https://(?:www\.)?" + re.escape(host) + r"/[\w./?=&@%-]+", url) else ""


def permalink(cfg, platform, pid):
    """Best effort public link; never affects the post. Returns '' when Meta does not give one."""
    pid = str(pid or "")
    if not re.fullmatch(r"(?=.*\d)[A-Za-z0-9_]+", pid):   # not "manual" or "csv"
        return ""
    field = "permalink_url" if platform == "facebook" else "permalink"
    # a Facebook feed post is <page id>_<post id>; a video or Reel id is read as it is
    ids = [f"{cfg.v['page_id']}_{pid}", pid] if platform == "facebook" and "_" not in pid else [pid]
    for one in ids:
        try:
            found = public_link(platform, graph(cfg, "GET", one, {"fields": field}, retries=0, timeout=30).get(field))
        except Exception as e:  # noqa: BLE001 - a missing link must never fail a run
            log("info", f"{platform}: no permalink for {one}", error=scrub(e))
            continue
        if found:
            return found
    return ""


def ig_publish(cfg, c, cover_url=None):
    kind = c.kind
    params = {"caption": c.captions["instagram"]}
    if kind == "photo":
        params["image_url"] = c.url
    else:
        params.update({"media_type": "REELS", "video_url": c.url, "share_to_feed": "true"})
        if cover_url:
            params["cover_url"] = cover_url
            c.cover_notes["instagram"] = "cover_url"
    container = None
    for attempt in range(3):  # first fetch from raw.githubusercontent can time out on Meta's side
        try:
            container = graph(cfg, "POST", f"{cfg.v['ig_user_id']}/media", params, timeout=120).get("id")
            break
        except ApiError as e:
            if e.auth or attempt == 2:
                raise
            log("warn", "instagram container create failed, retrying", error=str(e), attempt=attempt + 1)
            if attempt == 1 and "cover_url" in params:
                # last try goes without the custom cover so a cover problem can never block the Reel
                params.pop("cover_url")
                c.cover_notes["instagram"] = "dropped after errors (first frame used)"
                log("warn", "instagram: last try without cover_url")
            time.sleep(20 * (attempt + 1))
    if not container:
        raise ApiError(0, None, None, "no container id")
    ig_wait(cfg, container)
    r = publish_call(cfg, f"{cfg.v['ig_user_id']}/media_publish", {"creation_id": container}, ok=lambda r: r.get("id"))
    return r.get("id")


def cover_url_for(cfg, c):
    """Optional Reel cover: <date>_reel_cover.jpg next to the Reel (public raw URL), or None. Checked once per run."""
    if c.kind != "reel" or not cfg.yes("reel_cover"):
        return None
    if not hasattr(c, "_cover"):
        p = c.path.rsplit(".", 1)[0] + "_cover.jpg"
        st, ctype, size = head(cfg.raw_url(p))
        ok = st == 200 and ("jpeg" in ctype or "octet-stream" in ctype) and 0 <= size <= MAX_JPEG
        c._cover = cfg.raw_url(p) if ok else None
        if st == 200 and not ok:
            log("warn", "reel cover present but not usable (type/size); using the default cover", type=ctype, size=size)
    return c._cover


def multipart(fields, files):
    """multipart/form-data body (stdlib). files: {name: (filename, bytes, content_type)}."""
    boundary = "----ticketpost" + hashlib.sha1(str(time.time()).encode()).hexdigest()[:16]
    out = io.BytesIO()
    for k, v in fields.items():
        out.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for k, (fn, data, ctype) in files.items():
        out.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{fn}"\r\n'
                  f'Content-Type: {ctype}\r\n\r\n'.encode())
        out.write(data)
        out.write(b"\r\n")
    out.write(f"--{boundary}--\r\n".encode())
    return out.getvalue(), f"multipart/form-data; boundary={boundary}"


def fb_cover(cfg, c, video_id, cover_url):
    """Best effort: set the Facebook Reel/video thumbnail. Returns a short note; never raises."""
    try:
        req = urllib.request.Request(cover_url, headers={"User-Agent": f"ticketpost/{VERSION}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read(10 * 1024 * 1024 + 1)
        if len(data) > 10 * 1024 * 1024 or data[:2] != b"\xff\xd8":
            return "skipped (cover is not a JPEG under 10 MB)"
    except Exception as e:  # noqa: BLE001 - cover is optional
        return f"skipped (download failed: {e.__class__.__name__})"
    url = f"{cfg.v['graph_base'].rstrip('/')}/{cfg.v['graph_version']}/{video_id}/thumbnails"
    last = ""
    for k in range(max(1, cfg.i("fb_cover_tries"))):
        if k:
            time.sleep(cfg.i("fb_cover_wait_seconds"))  # the video may still be processing
        body, ctype = multipart({"is_preferred": "true", "access_token": cfg.token},
                                {"source": (os.path.basename(cover_url), data, "image/jpeg")})
        try:
            r = http_json("POST", url, headers={"Content-Type": ctype}, body=body, timeout=120)
            if r.get("success", True):
                return "thumbnail set"
            last = "not confirmed"
        except ApiError as e:
            last = str(e)
            if e.auth:
                break
    log("warn", "facebook reel cover not set (auto thumbnail kept)", error=last)
    return f"not set ({last[:120]})"


def publish(cfg, platform, c):
    kind = c.kind
    if kind == "carousel":
        return (fb_carousel(cfg, c) if platform == "facebook" else ig_carousel(cfg, c)), "carousel"
    if platform == "facebook":
        if kind == "photo":
            return fb_photo(cfg, c), "photo"
        try:
            # 1.1.0: episode/recap can run longer than the Reels API's 90 s, so they are normal video posts
            res = (fb_video_fallback(cfg, c), "video") if c.slot in HANDOFF else (fb_reel(cfg, c), "reel")
        except ApiError as e:
            # Fall back to a normal video post ONLY when the Reel was refused up front (permission/unsupported),
            # never after a possibly-successful publish (that could double-post).
            if (c.slot not in HANDOFF and cfg.yes("reel_fb_fallback_video") and e.http in (400, 403)
                    and getattr(e, "phase", "") == "start"):
                log("warn", "facebook reel refused, trying normal video post", error=str(e))
                res = fb_video_fallback(cfg, c), "video"
            else:
                raise
        # The post is already live here: the cover step is best effort and can never fail or repeat the post.
        cover = cover_url_for(cfg, c)
        vid = getattr(c, "fb_video_id", None)
        if cover and vid and cfg.yes("reel_fb_cover"):
            c.cover_notes["facebook"] = fb_cover(cfg, c, vid, cover)
        return res
    return ig_publish(cfg, c, cover_url_for(cfg, c)), ("reel" if kind == "reel" else "image")


# ------------------------------------------------------------------ 1.0.8 pinned first comment (best effort, never fails the post)
PIN_BLOCK = re.compile(r"^PINNED COMMENT:[ \t]*\n(.*?)(?:\n[ \t]*\n|\Z)", re.M | re.S)
PIN_MAX = 1000
COMMENT_CHECK_TRIES = 3


def pinned_text(txt):
    """The PINNED COMMENT block of a daily txt (same rule as tools/pinned_comment.py read_block), or ''."""
    m = PIN_BLOCK.search(txt or "")
    if not m:
        return ""
    return "\n".join(l.rstrip() for l in m.group(1).strip().splitlines())[:PIN_MAX].strip()


def comment_norm(text):
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def comment_owner(entry):
    """Condition 1: only a post that is confirmed AND belongs to this runner gets its first comment from this runner."""
    pid = str(entry.get("id") or "")
    if not pid or pid in ("csv", "manual"):
        return False
    s = entry.get("state")
    if s == "POSTED":                       # published by this runner, or `resolve --posted <id>` on this runner
        return True
    if s == "ALREADY" and entry.get("reconciled_from") and entry.get("how") == "caption":
        return True                          # our own uncertain attempt, later found live by its caption
    return False


def find_own_comment(cfg, platform, pid, text):
    """Condition 2: id of a comment by the Page (FB) / the account (IG) with the same text on this post, else None.
    Raises ApiError when the comments can't be read (callers then do NOT comment)."""
    want = comment_norm(text)
    if platform == "facebook":
        data = graph(cfg, "GET", f"{pid}/comments", {"fields": "id,message,from{id}", "filter": "toplevel",
                                                      "order": "reverse_chronological", "limit": 100}).get("data", [])
        for x in data:
            if str((x.get("from") or {}).get("id", "")) == str(cfg.v["page_id"]) and comment_norm(x.get("message")) == want:
                return x.get("id") or "?"
        return None
    me = cfg.v.get("ig_username", "").lower()
    data = graph(cfg, "GET", f"{pid}/comments", {"fields": "id,text,username", "limit": 50}).get("data", [])
    for x in data:
        if (x.get("username") or "").lower() == me and comment_norm(x.get("text")) == want:
            return x.get("id") or "?"
    return None


def first_comments(cfg, c, day_st, results, platforms, summary):
    """Write the PINNED COMMENT as first comment where this runner owns a confirmed post. Never raises, never changes
    the slot result; returns alert lines (one per platform, only the first time something goes wrong)."""
    out, alerts = {}, []
    try:
        if not cfg.yes("pinned_comment"):
            return alerts
        owned = [p for p in platforms if comment_owner(results.get(p) or {})
                 and (day_st.get(p) or {}).get("comment", {}).get("state") in (None, "CHECK_FAILED", "UNKNOWN")]
        if not owned:
            return alerts
        _, _, folder, _, tsuf, _, _ = SLOTS[c.slot]
        try:
            # 1.2.0: a carousel takes its (optional) PINNED COMMENT from the carousel file only
            txt, _ = gh_get_file(cfg, c.txt_path or f"{month_dir(c.day)}/{folder}/{c.day.isoformat()}{tsuf}")
        except ApiError as e:
            log("warn", f"pinned comment: daily txt not readable, trying again next run: {e}", slot=c.slot)
            summary["comments"] = {p: "txt not readable, next run" for p in owned}
            return alerts
        text = pinned_text(txt.decode("utf-8", "replace") if txt else "")
        now = cfg.now().isoformat(timespec="seconds")
        for p in owned:
            entry = day_st.setdefault(p, dict(results[p]))
            rec = dict(entry.get("comment") or {})
            pid = str(results[p]["id"])
            if not text:
                entry["comment"] = {"state": "NO_TEXT", "at": now}
                out[p] = "no PINNED COMMENT block in the txt: none written"
                continue
            if cfg.dry:
                out[p] = f"DRY RUN: would check for, then write, the first comment on {pid}"
                continue
            try:
                have = find_own_comment(cfg, p, pid, text)
            except ApiError as e:
                tries = int(rec.get("tries", 0)) + 1
                if tries >= COMMENT_CHECK_TRIES:
                    entry["comment"] = {"state": "FAILED", "at": now, "error": f"duplicate check: {e}"[:200]}
                    out[p] = f"not written: comments could not be read {tries} times ({e})"
                    alerts.append(f"{p}: pinned comment NOT written (comments could not be read: {e}). The post is "
                                  f"fine. Paste it by hand if you want it.")
                else:
                    entry["comment"] = {"state": "CHECK_FAILED", "tries": tries, "at": now, "error": str(e)[:200]}
                    out[p] = f"duplicate check failed ({e}); next run checks again, nothing written"
                log("warn", f"pinned comment on {p}: duplicate check failed", slot=c.slot, error=str(e))
                continue
            if have:
                entry["comment"] = {"state": "EXISTS", "id": have, "at": now}
                out[p] = f"already there (comment id {have}), not written again"
                if rec.get("state") == "UNKNOWN":
                    log("info", f"pinned comment on {p}: the earlier unclear attempt is there", slot=c.slot, id=have)
                continue
            if rec.get("state") == "UNKNOWN":
                out[p] = "earlier attempt had no clear answer and is not visible; not written again"
                continue
            try:
                r = graph(cfg, "POST", f"{pid}/comments", {"message": text}, retries=0,
                          timeout=cfg.i("comment_timeout_seconds"))
                cid = r.get("id")
                if not cid:
                    raise ApiError(200, None, None, "comment call answered with no id", transient=True, outcome="unknown")
                entry["comment"] = {"state": "DONE", "id": cid, "at": now}
                out[p] = f"written (comment id {cid}); pin it in the app"
                log("info", f"pinned comment written on {p}", slot=c.slot, id=cid)
            except ApiError as e:
                tries = int(rec.get("tries", 0)) + 1
                if e.outcome == "not_sent" and tries < COMMENT_CHECK_TRIES:
                    # never reached Meta (network before sending, rate limit): safe to try on the next run
                    entry["comment"] = {"state": "CHECK_FAILED", "tries": tries, "at": now, "error": str(e)[:200]}
                    out[p] = f"not sent ({e}); next run tries again"
                elif e.outcome == "unknown":
                    entry["comment"] = {"state": "UNKNOWN", "at": now, "error": str(e)[:200]}
                    out[p] = f"no clear answer ({e}); not retried"
                    alerts.append(f"{p}: the pinned comment call had no clear answer ({e}). It may be there; check before "
                                  f"pinning. TicketPost will not write it again. The post is fine.")
                else:
                    entry["comment"] = {"state": "FAILED", "at": now, "error": str(e)[:200]}
                    out[p] = f"refused ({e}); not retried"
                    alerts.append(f"{p}: pinned comment NOT written ({e}). The post is fine. Paste it by hand if you "
                                  f"want it.")
                log("warn", f"pinned comment on {p} not written", slot=c.slot, error=str(e))
    except Exception as e:   # noqa: BLE001  condition 3: nothing in this step may touch the post's result
        log("warn", f"pinned comment step stopped: {e.__class__.__name__}: {e}", slot=getattr(c, "slot", ""))
        out["error"] = f"{e.__class__.__name__}"
    if out:
        summary["comments"] = out
    return alerts


def comment_alert(cfg, name, day, alerts):
    if alerts and not cfg.dry:
        notify(cfg, f"Ticket Closed: {name} pinned comment", f"{day} {name} ({cfg.v['runner']})\n" + "\n".join(alerts),
               "warning")


# ------------------------------------------------------------------ notifications / health pings (best effort)
def notify(cfg, title, body, tags="white_check_mark"):
    url = os.environ.get("FB_NTFY_URL", "")
    if not url or cfg.dry:
        return
    hdr = {"Title": re.sub(r"[^\x20-\x7e]", "", title)[:80], "Tags": tags}
    if os.environ.get("FB_NTFY_TOKEN"):
        hdr["Authorization"] = "Bearer " + os.environ["FB_NTFY_TOKEN"]
    with contextlib.suppress(Exception):
        urllib.request.urlopen(urllib.request.Request(url, data=scrub(body).encode()[:3800], headers=hdr, method="POST"),
                               timeout=20).read()


def hc_ping(cfg, key, what="", body=""):
    url = os.environ.get(f"HC_URL_{key.upper()}", "").strip()
    if not url or cfg.dry:
        return
    if not url.startswith("https://"):
        log("warn", f"HC_URL_{key.upper()} is not https, not pinged")
        return
    with contextlib.suppress(Exception):
        urllib.request.urlopen(urllib.request.Request(url.rstrip("/") + (f"/{what}" if what else ""),
                                                      data=scrub(body).encode()[:9000], method="POST",
                                                      headers={"User-Agent": f"ticketpost/{VERSION}"}), timeout=15).read()


# ------------------------------------------------------------------ status write-back to schedule.csv
def set_cell(rows, n, name, value):
    """Set a named cell, adding the column at the end of the header when the file does not have it yet."""
    head = [h.strip() for h in rows[0]]
    if name not in head:
        rows[0].append(name)
        head.append(name)
    col = head.index(name)
    while len(rows[n]) <= col:
        rows[n].append("")
    rows[n][col] = value


def get_cell(rows, n, name):
    head = [h.strip() for h in rows[0]]
    col = head.index(name) if name in head else None
    return rows[n][col].strip() if col is not None and col < len(rows[n]) else ""


def local_time(cfg):
    return cfg.now().strftime("%Y-%m-%d %I:%M %p ET")


def status_text(cfg, entry):
    s = entry.get("state")
    if s == "POSTED":
        return f"POSTED {entry['at_local']} via {cfg.v['runner']} Graph API ({entry['kind']} id {entry['id']})"
    if s == "ALREADY" and entry.get("id") not in (None, "csv"):   # 1.0.6: reconciled by the live check
        return f"POSTED {entry.get('at_local', '')} via {cfg.v['runner']} live check ({entry.get('how')}, id {entry['id']})"
    if s == "FAILED":   # 1.0.5: replaces our own claim so other runners don't wait for the TTL
        return f"FAILED {entry.get('at_local', '')} via {cfg.v['runner']}: {str(entry.get('error', ''))[:120]}"
    if s == "UNKNOWN":
        return f"UNKNOWN since {entry['since']} via {cfg.v['runner']}: {str(entry.get('error', ''))[:100]}"
    if s == "NEEDS_REVIEW":
        return (f"NEEDS_REVIEW since {entry['since']} via {cfg.v['runner']}: not found on the page after "
                f"{entry.get('age', '?')} min; not reposted")
    if s == "CLEAR":      # ticketpost resolve --repost
        return ""
    return None


# ------------------------------------------------------------------ 1.0.5 cross-runner claim in schedule.csv
CLAIM_RE = re.compile(r"^POSTING since (\S+) via (\S+)")
UNC_RE = re.compile(r"^(UNKNOWN|NEEDS_REVIEW) since (\S+) via (\S+)")


def claim_state(cfg, cell):
    """('posted', None) | ('claimed', runner) for a fresh claim by ANOTHER runner |
    ('uncertain', (UNKNOWN|NEEDS_REVIEW, since, runner)) for any runner, ourselves included | ('free', None)."""
    cur = (cell or "").strip()
    if cur.upper().startswith("POSTED"):
        return "posted", None
    u = UNC_RE.match(cur)
    if u:
        return "uncertain", (u.group(1), u.group(2), u.group(3))
    m = CLAIM_RE.match(cur)
    if m and m.group(2) != cfg.v["runner"]:
        with contextlib.suppress(ValueError):
            age = (cfg.now() - cell_time(cfg, m.group(1))).total_seconds() / 60
            if -5 <= age < cfg.i("claim_ttl_minutes"):
                return "claimed", m.group(2)
    return "free", None


def claim(cfg, c, plats):
    """Write 'POSTING since <now> via <runner>' for plats in one compare-and-swap commit.
    Returns (owned, others, note): owned = platforms we may post now, others = {platform: 'posted' | runner}."""
    if not cfg.yes("claim") or not cfg.yes("status_writeback") or not cfg.gh_token or c.row_n is None:
        if cfg.v["role"] == "backup":
            return [], {p: "no claim possible (backup fails closed)" for p in plats}, "no-claim"
        return list(plats), {}, "claims off"
    for attempt in range(4):
        try:
            data, sha = gh_get_file(cfg, c.csv_path)
            rows = parse_csv(data)
            n, row, idx = find_row(rows, c.day, c.slot)
            if n is None:
                return list(plats), {}, "row not found"
            owned, others = [], {}
            for p in plats:
                col = idx.get(STATUS_COL[p])
                cell = rows[n][col] if col is not None and col < len(rows[n]) else ""
                state, who = claim_state(cfg, cell)
                if state == "posted":
                    others[p] = "posted"
                elif state == "claimed":
                    others[p] = who
                elif state == "uncertain":
                    others[p] = f"{who[0]} in schedule.csv ({who[2]}); not posting until it is resolved"
                else:
                    owned.append(p)
            if not owned:
                return [], others, "nothing to claim"
            stamp = cfg.now().isoformat(timespec="seconds")
            for p in owned:
                col = idx.get(STATUS_COL[p])
                if col is None:
                    continue
                while len(rows[n]) <= col:
                    rows[n].append("")
                rows[n][col] = f"POSTING since {stamp} via {cfg.v['runner']}"
            gh_put_file(cfg, c.csv_path, dump_csv(rows), sha,
                        f"claim: {c.day} {SLOTS[c.slot][0]} posting ({cfg.v['runner']})")
            c.claim_stamp = stamp   # 1.0.6 fencing token: write-back replaces only this exact claim with FAILED
            return owned, others, "claimed"
        except ApiError as e:
            if e.http in (409, 422) and attempt < 3:   # someone else committed: re-read and decide again
                time.sleep(2 + attempt * 2)
                continue
            log("warn", "claim write failed", error=str(e))
            if cfg.v["role"] == "backup":
                return [], {p: "claim failed (backup fails closed)" for p in plats}, f"failed: {e.http}"
            return list(plats), {}, f"claim failed ({e.http}), primary posts anyway"
    if cfg.v["role"] == "backup":
        return [], {p: "claim conflicts (backup fails closed)" for p in plats}, "conflicts"
    return list(plats), {}, "claim conflicts, primary posts anyway"


def may_replace(cfg, cur, entry, stamp=None):
    """1.0.6 fencing for status write-back. Returns (ok, reason).
    Never over POSTED. Never over another runner's FRESH claim (it may be posting right now; a late answer of ours must
    not erase it). FAILED only replaces our own claim (same stamp when we know it). CLEAR (resolve --repost) only
    replaces UNKNOWN / NEEDS_REVIEW or our own claim. POSTED, live-check POSTED, UNKNOWN and NEEDS_REVIEW may replace
    anything else (empty, our claim, an expired claim, UNKNOWN, NEEDS_REVIEW, other text)."""
    cur = (cur or "").strip()
    state = entry.get("state")
    if cur.upper().startswith("POSTED"):
        return False, "already POSTED"
    m = CLAIM_RE.match(cur)
    own = bool(m and m.group(2) == cfg.v["runner"])
    if m and not own and claim_state(cfg, cur)[0] == "claimed":
        return False, f"newer claim by {m.group(2)} since {m.group(1)}"
    if state == "FAILED":
        return (own and (not stamp or m.group(1) == stamp)), "FAILED only replaces our own claim"
    if state == "CLEAR":
        return (own or bool(UNC_RE.match(cur))), "clear only replaces UNKNOWN/NEEDS_REVIEW or our claim"
    return True, ""


def writeback(cfg, c, results):
    if cfg.dry or not cfg.yes("status_writeback") or not cfg.gh_token or c.row_n is None:
        return "skipped"
    kept = []
    try:
        return _writeback(cfg, c, results, kept)
    finally:
        if kept:
            # our post went out but another runner holds a newer claim: possible double post, tell David
            log("warn", "posted, but another runner holds a newer claim; status cell left as is", detail="; ".join(kept))
            notify(cfg, f"Ticket Closed: check {SLOTS[c.slot][0]} for a double post",
                   f"{c.day} {SLOTS[c.slot][0]}: {cfg.v['runner']} posted, but " + "; ".join(kept) +
                   ". If both posted, delete one in the app.", "warning")


def _writeback(cfg, c, results, kept):
    for attempt in range(4):
        try:
            data, sha = gh_get_file(cfg, c.csv_path)
            rows = parse_csv(data)
            n, row, idx = find_row(rows, c.day, c.slot)
            if n is None:
                return "row not found"
            changed = False
            for p, entry in results.items():
                txt = status_text(cfg, entry)
                if c.slot in HANDOFF and entry.get("state") == "CLEAR":
                    txt = "RETRY (cleared by resolve)"   # 1.1.0: blank would mean "not the boxes' row"
                col = idx.get(STATUS_COL[p])
                if txt is None or col is None:
                    continue
                cur = rows[n][col] if col < len(rows[n]) else ""
                ok, why = may_replace(cfg, cur, entry, getattr(c, "claim_stamp", None))
                if not ok:
                    if why.startswith("newer claim") and entry.get("state") == "POSTED":
                        kept.append(f"{p}: {why}")
                    continue
                while len(rows[n]) <= col:
                    rows[n].append("")
                rows[n][col] = txt
                changed = True
                if entry.get("link") and not get_cell(rows, n, URL_COL[p]):   # 1.3.0
                    set_cell(rows, n, URL_COL[p], entry["link"])
            if c.cards and any(e.get("state") in ("POSTED", "ALREADY") for e in results.values()):
                note = f"carousel, {len(c.cards)} cards: {c.slot}-1..{len(c.cards)}"
                old_note = rows[n][idx["Notes"]] if "Notes" in idx and idx["Notes"] < len(rows[n]) else ""
                want = {"File": c.cards[0], "Raw URL (public)": cfg.raw_url(c.cards[0]),
                        "Notes": old_note if note in old_note else "; ".join(x for x in (note, old_note) if x)}
                for name, value in want.items():
                    col = idx.get(name)
                    if col is None:
                        continue
                    while len(rows[n]) <= col:
                        rows[n].append("")
                    if rows[n][col] != value:
                        rows[n][col] = value
                        changed = True
            if not changed:
                return "nothing to change" + (" (kept newer claim)" if kept else "")
            gh_put_file(cfg, c.csv_path, dump_csv(rows), sha,
                        f"status: {c.day} {SLOTS[c.slot][0]} {'/'.join(sorted({e.get('state', '').lower() for e in results.values()}))} ({cfg.v['runner']})")
            return "written"
        except ApiError as e:
            if e.http in (409, 422) and attempt < 3:   # someone else committed: re-read and re-apply
                time.sleep(3 + attempt * 3)
                kept.clear()
                continue
            log("warn", "status write-back failed", error=str(e))
            return f"failed: {e.http}"
    return "failed: conflicts"


# ------------------------------------------------------------------ run one slot
def run_slot(cfg, slot, day=None, platforms=None, allow_early=False, source="timer"):
    day = day or cfg.now().date()
    platforms = platforms or cfg.platforms()
    name, hhmm = SLOTS[slot][0], SLOTS[slot][1]
    summary = {"slot": slot, "date": day.isoformat(), "source": source, "dry_run": cfg.dry, "platforms": {}}
    if slot not in cfg.listed("slots") and not (cfg.dry and slot in HANDOFF):   # 1.1.0: dry = shadow run
        log("info", f"{name} is switched off on this runner (slots = {cfg.v['slots']}): nothing posted", slot=slot)
        summary["error"] = "slot switched off"
        return EXIT_OK, summary
    if slot in HANDOFF:
        try:
            row, hhmm = handoff_info(cfg, slot, day)
        except (ApiError, ValueError) as e:
            log("warn", f"schedule.csv not readable, retrying later: {e}", slot=slot)
            summary["error"] = f"not ready: {e}"
            return EXIT_NOT_READY, summary
        cells = {p: (row or {}).get(STATUS_COL[p], "").strip().upper() for p in platforms}
        mine = [p for p in platforms if cells[p].startswith(HANDOFF_OK)]
        if row is None or (not mine and not cfg.dry):
            held = any(v.startswith(("HELD", "HOLD")) for v in cells.values())
            why = ("no row for this date" if row is None else "held in schedule.csv" if held else
                   "not handed to the boxes (status cell does not start 'To post')")
            log("info", f"{name}: {why}: nothing posted", slot=slot)
            summary["error"] = why
            if held:
                hc_ping(cfg, slot, "", f"{name} {day}: held, nothing posted")
            return EXIT_OK, summary
        summary["handed_to_boxes"] = mine
        if not cfg.dry:
            for p in platforms:
                if p not in mine:
                    summary["platforms"][p] = "left alone (status cell does not hand it to the boxes)"
            platforms = mine
    due = slot_dt(cfg, day, hhmm)
    if not cfg.dry:
        if day != cfg.now().date():
            log("error", "real posts are allowed for today's slots only", slot=slot, date=day.isoformat())
            return EXIT_USAGE, summary
        lag = 30 if cfg.v["role"] == "backup" else -2   # these timers poll, so the backup's +30 min is enforced here
        if slot in HANDOFF and not allow_early and cfg.now() < due + dt.timedelta(minutes=lag):
            log("info", f"{name} is due at {hhmm} ET, not yet", slot=slot)   # these timers poll: not an error
            summary["error"] = "not due yet"
            return EXIT_OK, summary
        if not allow_early and cfg.now() < due - dt.timedelta(minutes=cfg.i("early_minutes")):
            log("error", f"{name} is due at {hhmm} ET; refusing to post early", slot=slot)
            return EXIT_USAGE, summary
        if not cfg.token:
            log("error", "FB_PAGE_TOKEN is empty: nothing posted")
            return EXIT_FAIL, summary
        win_end = window_end(cfg, day, slot, hhmm)
        if cfg.now() > win_end:
            # Posting after the slot's window would confuse the time-window duplicate guard of the next slot.
            log("error", f"{name} window closed at {win_end.strftime('%H:%M')} ET; not posting late", slot=slot)
            summary["error"] = "window closed"
            return EXIT_USAGE, summary
        if os.path.exists(os.path.join(cfg.v["state_dir"], "PAUSE")):
            log("warn", "paused (PAUSE file): nothing posted", slot=slot)
            summary["error"] = "paused"
            hc_ping(cfg, slot, "fail", f"{name} {day}: ticketpost is PAUSED on {cfg.v['runner']}")
            return EXIT_OK, summary
    with locked(cfg):
        st = load_state(cfg)
        day_st = st.setdefault(day.isoformat(), {}).setdefault(slot, {})
        try:
            c = load_content(cfg, slot, day)
            check_media(cfg, c)
            if c.kind == "carousel" and not cfg.dry:
                wait_for_daily_build(cfg, c)
        except NotReady as e:
            log("warn", f"not ready: {e}", slot=slot)
            summary["error"] = f"not ready: {e}"
            write_status(cfg, st, summary)
            return EXIT_NOT_READY, summary
        except (ApiError, ValueError) as e:
            if cfg.v["role"] == "backup" and isinstance(e, ApiError) and e.transient:
                # 1.0.6 (12/18): a backup that can't reach GitHub/media posts nothing anyway (it fails closed) and
                # the primary owns the slot's alert. Before this, a backup blip at 21:10 flipped tc-reel DOWN on
                # Dec 17 although the Reel was already up on both platforms. No ping either way: a slot that is
                # really missing still goes DOWN when no success ping arrives within the Healthchecks grace.
                log("warn", f"backup could not run the content check, retrying later, no alert: {e}", slot=slot)
                summary["error"] = f"not ready (backup, network): {e}"
                write_status(cfg, st, summary)
                return EXIT_NOT_READY, summary
            log("error", f"content check failed: {e}", slot=slot)
            summary["error"] = str(e)
            hc_ping(cfg, slot, "fail", f"{name} {day}: content check failed: {e}")
            notify(cfg, f"Ticket Closed: {name} NOT posted", f"{day} {name}: content check failed: {scrub(e)}", "warning")
            write_status(cfg, st, summary)
            return EXIT_FAIL, summary
        results, failures, todo, deferred = {}, [], [], []
        fresh = []   # platforms published by THIS run (only these send the "posted" alert)
        unknown_wait, review_new, review_open, alert_lines = [], [], [], []   # 1.0.6 uncertain outcomes
        # Pass 1: guard every platform (local state, caption, csv POSTED, live Graph)
        for p in platforms:
            prev = day_st.get(p, {})
            if prev.get("state") in ("POSTED", "ALREADY"):
                results[p] = prev
                summary["platforms"][p] = f"already done ({prev.get('state').lower()}, id {prev.get('id')})"
                continue
            probs = check_caption(p, c.captions[p])
            if slot == "episode" and (handoff_mark(c.captions[p]) or ("",))[0] != "episode":
                probs.append("first line needs 'Episode N' (duplicate guard)")
            if probs:
                failures.append(f"{p}: caption {', '.join(probs)}")
                summary["platforms"][p] = "caption problem: " + ", ".join(probs)
                continue
            try:
                found, how = (remote_find(cfg, p, slot, day, c.captions[p], other_captions(c.rows, day, p),
                                          carousel=c.kind == "carousel") if cfg.token else (None, None))
            except ApiError as e:
                failures.append(f"{p}: duplicate check failed ({e})")
                summary["platforms"][p] = f"duplicate check failed, not posted: {e}"
                continue
            if found:
                entry = {"state": "ALREADY", "id": found, "how": how, "at": cfg.now().isoformat(timespec="seconds"),
                         "at_local": local_time(cfg)}
                if prev.get("state") in ("UNKNOWN", "NEEDS_REVIEW", "PENDING"):
                    entry["reconciled_from"] = prev.get("state")
                    log("info", f"{name} on {p}: earlier uncertain attempt is live (reconciled)", slot=slot, id=found)
                day_st[p] = entry
                results[p] = entry
                summary["platforms"][p] = f"already on {p} ({how}, id {found})"
                if how == "time-window":
                    notify(cfg, f"Ticket Closed: check {name} on {p}",
                           f"{day} {name}: a post of the same type exists in this slot's window but the caption differs. "
                           f"Not posting again (id {found}). Check it in the app.", "eyes")
                continue
            # 1.0.6: schedule.csv POSTED (e.g. ticketpost resolve on another runner) settles an uncertain local entry
            cell = c.row.get(STATUS_COL[p], "") if c.row else ""
            cstate, cinfo = claim_state(cfg, cell)
            local_unc = prev.get("state") in ("UNKNOWN", "NEEDS_REVIEW") or (
                prev.get("state") == "PENDING" and prev.get("outcome") != "safe")
            if cstate == "posted" and local_unc:
                entry = {"state": "ALREADY", "id": "csv", "how": "schedule.csv POSTED",
                         "at": cfg.now().isoformat(timespec="seconds")}
                day_st[p] = entry
                results[p] = entry
                summary["platforms"][p] = "already POSTED per schedule.csv (earlier uncertain attempt settled there)"
                continue
            if local_unc or cstate == "uncertain":
                # An earlier publish call may have worked and the live check does not show it (yet). Never repost.
                if local_unc:
                    since = prev.get("since") or dt.datetime.fromtimestamp(prev.get("ts", 0), cfg.tz).isoformat(
                        timespec="seconds")
                    who = cfg.v["runner"]
                else:
                    since, who = cinfo[1], cinfo[2]
                try:
                    age = (cfg.now() - cell_time(cfg, since)).total_seconds() / 60
                except (ValueError, TypeError):
                    age = cfg.i("unknown_review_minutes")
                flagged = prev.get("state") == "NEEDS_REVIEW" or (cstate == "uncertain" and cinfo[0] == "NEEDS_REVIEW")
                where = who if who != "GitHubActions" else "tc-gvm or HermesBox"
                how_fix = (f"run on {where}: sudo ticketpost-admin resolve {slot} {p} --posted <post id> (it is live) "
                           f"or --repost (it is not)")
                if flagged:
                    if prev.get("state") != "NEEDS_REVIEW":
                        day_st[p] = {"state": "NEEDS_REVIEW", "since": since, "ts": time.time(), "age": int(age)}
                    review_open.append(p)
                    summary["platforms"][p] = f"NEEDS_REVIEW (since {since} via {who}); waiting for David. {how_fix}"
                elif age >= cfg.i("unknown_review_minutes"):
                    entry = {"state": "NEEDS_REVIEW", "since": since, "ts": time.time(), "age": int(age),
                             "error": prev.get("error", "")}
                    day_st[p] = entry
                    results[p] = entry
                    review_new.append(p)
                    summary["platforms"][p] = (f"NEEDS_REVIEW: an attempt at {since} via {who} had no clear answer and "
                                               f"the post is still not on {p} after {int(age)} min. Not reposting.")
                    alert_lines.append(f"{p}: not found after {int(age)} min. Check the app, then {how_fix}")
                else:
                    if local_unc and prev.get("state") != "UNKNOWN":
                        # run stopped between publish and the state write: record it as UNKNOWN (blocks other runners)
                        entry = {"state": "UNKNOWN", "since": since, "ts": time.time(),
                                 "error": prev.get("error") or "run stopped between the publish call and the state write"}
                        day_st[p] = entry
                        results[p] = entry
                    elif local_unc and not cell.strip().startswith("UNKNOWN"):
                        results[p] = prev   # re-try writing our UNKNOWN cell (an earlier write-back may have failed)
                    unknown_wait.append(p)
                    summary["platforms"][p] = (f"UNKNOWN since {since} via {who}: not on {p} yet; checking again, "
                                               f"never reposted automatically")
                continue
            if prev.get("state") == "PENDING":
                age = time.time() - prev.get("ts", 0)
                if age < 900:
                    failures.append(f"{p}: previous attempt still settling ({int(age)} s), retry later")
                    summary["platforms"][p] = "previous attempt pending, not retried yet"
                    continue
            if c.row and claim_state(cfg, c.row.get(STATUS_COL[p], ""))[0] != "free":
                state, who = claim_state(cfg, c.row.get(STATUS_COL[p], ""))
                if state == "posted":
                    entry = {"state": "ALREADY", "id": "csv", "how": "schedule.csv POSTED",
                             "at": cfg.now().isoformat(timespec="seconds")}
                    day_st[p] = entry
                    results[p] = entry
                    summary["platforms"][p] = "already POSTED per schedule.csv (live check found nothing yet)"
                else:
                    deferred.append(p)
                    summary["platforms"][p] = f"{who} is posting it now (claim in schedule.csv); retry later"
                continue
            if cfg.dry:
                cov = cover_url_for(cfg, c)
                what = (f"carousel of {len(c.cards)} cards as ONE post ({c.cards[0].rsplit('/', 1)[-1]} .. "
                        f"{c.cards[-1].rsplit('/', 1)[-1]})" if c.cards else f"{c.kind} {c.path}")
                summary["platforms"][p] = f"DRY RUN ({cfg.v['role']}): would claim + post {what}" + (
                    f" with cover {cov.rsplit('/', 1)[-1]}" if cov else "")
                continue
            todo.append(p)
        # Pass 2: claim in schedule.csv (one compare-and-swap commit), then post what we own
        if todo:
            owned, others, note = claim(cfg, c, todo)
            summary["claim"] = note
            for p, who in others.items():
                if who == "posted":
                    entry = {"state": "ALREADY", "id": "csv", "how": "schedule.csv POSTED",
                             "at": cfg.now().isoformat(timespec="seconds")}
                    day_st[p] = entry
                    results[p] = entry
                    summary["platforms"][p] = "already POSTED per schedule.csv"
                else:
                    deferred.append(p)
                    summary["platforms"][p] = f"not posted: {who}"
            for p in owned:
                # no "outcome" key: if the run dies before the next save, the next run treats this as UNKNOWN
                day_st[p] = {"state": "PENDING", "ts": time.time(), "since": cfg.now().isoformat(timespec="seconds")}
                save_state(cfg, st)
                try:
                    pid, kind = publish(cfg, p, c)
                    entry = {"state": "POSTED", "id": pid, "kind": kind, "at": cfg.now().isoformat(timespec="seconds"),
                             "at_local": cfg.now().strftime("%Y-%m-%d %I:%M %p ET"), "by": cfg.v["runner"],
                             "source": source}
                    if c.cover_notes.get(p):
                        entry["cover"] = c.cover_notes[p]
                    day_st[p] = entry
                    results[p] = entry
                    fresh.append(p)
                    save_state(cfg, st)   # the post is recorded before the extra link lookup
                    entry["link"] = permalink(cfg, p, pid)
                    summary["platforms"][p] = f"POSTED ({kind} id {pid})" + (
                        f", cover: {entry['cover']}" if entry.get("cover") else "") + (
                        f" {entry['link']}" if entry.get("link") else "")
                    log("info", f"posted {name} to {p}", slot=slot, id=pid)
                except ApiError as e:
                    if is_uncertain(e):
                        since = cfg.now().isoformat(timespec="seconds")
                        entry = {"state": "UNKNOWN", "since": since, "ts": time.time(), "error": str(e)[:200]}
                        day_st[p] = entry
                        results[p] = entry
                        failures.append(f"{p}: UNKNOWN ({e})")
                        summary["platforms"][p] = (f"UNKNOWN: {e}. It may be live; the next runs check the page and "
                                                   f"never repost it automatically")
                        alert_lines.append(f"{p}: the publish call had no clear answer ({e}). It may be live. "
                                           f"TicketPost checks the page on its next runs and will not repost it.")
                        log("error", f"post to {p} has an unknown outcome", slot=slot, error=str(e))
                        save_state(cfg, st)
                        continue
                    day_st[p] = {"state": "FAILED" if not e.transient else "PENDING", "ts": time.time(),
                                 "error": str(e)[:200]}
                    if e.transient:
                        day_st[p]["outcome"] = "safe"   # failed before anything could go public: a later retry is safe
                    if not e.transient:
                        # a definite refusal: release our claim so the backup can try (transient = keep the claim)
                        results[p] = {"state": "FAILED", "error": str(e)[:120],
                                      "at_local": cfg.now().strftime("%Y-%m-%d %I:%M %p ET")}
                    failures.append(f"{p}: {e}")
                    summary["platforms"][p] = f"FAILED: {e}"
                    log("error", f"post to {p} failed", slot=slot, error=str(e))
                save_state(cfg, st)
        to_write = {p: r for p, r in results.items()
                    if r.get("state") in ("POSTED", "FAILED", "UNKNOWN", "NEEDS_REVIEW")
                    or (r.get("state") == "ALREADY" and r.get("id") not in (None, "csv")
                        and not claim_state(cfg, c.row.get(STATUS_COL[p], "") if c.row else "")[0] == "posted")}
        if not cfg.dry:
            for p, r in to_write.items():   # 1.3.0: posts found by the live check get their link too
                if r.get("state") in ("POSTED", "ALREADY") and not r.get("link"):
                    r["link"] = permalink(cfg, p, r.get("id"))
        summary["writeback"] = writeback(cfg, c, to_write) if to_write else "nothing to change"
        if not cfg.dry and str(summary["writeback"]).startswith("failed") and any(
                r.get("state") in ("POSTED", "UNKNOWN", "NEEDS_REVIEW") for r in to_write.values()):
            # 1.0.6: other runners rely on this cell; without it they only have the live check
            alert_lines.append(f"schedule.csv status not written ({summary['writeback']}); other runners rely on "
                               f"the live check only")
            log("warn", "status write-back failed after a post/uncertain result", slot=slot, detail=summary["writeback"])
        # 1.0.8: first comment where this runner owns a confirmed post (never changes rc, cells or pings)
        comment_alerts = first_comments(cfg, c, day_st, results, platforms, summary)
        save_state(cfg, st)
        write_status(cfg, st, summary)
    comment_alert(cfg, name, day, comment_alerts)
    lines = [f"{p}: {v}" for p, v in summary["platforms"].items()]
    failures += [f"{p}: NEEDS_REVIEW" for p in review_new]
    if (deferred or unknown_wait) and not failures and not review_open:
        log("info", "waiting (another runner's claim or an unconfirmed earlier attempt); this run retries later",
            slot=slot, platforms=",".join(deferred + unknown_wait))
        if alert_lines and not cfg.dry:
            notify(cfg, f"Ticket Closed: {name} status note", f"{day} {name} ({cfg.v['runner']})\n" + "\n".join(alert_lines), "warning")
        return EXIT_NOT_READY, summary
    if failures or review_open:
        hc_ping(cfg, slot, "fail", f"{name} {day}\n" + "\n".join(lines))
        if failures and not cfg.dry:   # an open NEEDS_REVIEW was already announced once: Healthchecks only
            title = ("NEEDS REVIEW" if review_new else "outcome unknown" if any("UNKNOWN" in f for f in failures)
                     else "problem")
            notify(cfg, f"Ticket Closed: {name} {title}", f"{day} {name} ({cfg.v['runner']})\n" + "\n".join(alert_lines + lines),
                   "warning")
        return EXIT_FAIL, summary
    if alert_lines and not cfg.dry:
        notify(cfg, f"Ticket Closed: {name} status note", f"{day} {name} ({cfg.v['runner']})\n" + "\n".join(alert_lines), "warning")
    fill_today(cfg, day)   # 1.3.0: a link Meta did not give at post time is picked up by a later run
    hc_ping(cfg, slot, "", f"{name} {day} ok ({cfg.v['runner']})\n" + "\n".join(lines))
    if fresh:   # 1.1.0: retry runs after a post no longer repeat the "posted" alert
        notify(cfg, f"Ticket Closed: {name} posted", f"{day} {name} via {cfg.v['runner']}\n" + "\n".join(lines))
    return EXIT_OK, summary


# ------------------------------------------------------------------ 1.3.0 post links
ID_IN_STATUS = {   # tried in order; the first "... id N" in a cell is the post id (a later "photo id"/"video id" is not)
    "facebook": (re.compile(r"\b(\d{8,}_\d{8,})\b"), re.compile(r"\bid ((?:[A-Z]_)?\d+)\b"), re.compile(r"\b(\d{15,})\b")),
    "instagram": (re.compile(r"\bid (\d+)\b"), re.compile(r"\b(1[78]\d{15})\b")),
}
WENT_OUT = ("POSTED", "SCHEDULED/POSTED", "MANUAL", "AUTO-POST")


def status_id(platform, cell):
    """The post id a status cell records, or '' (only cells that say the post went out)."""
    if not (cell or "").strip().upper().startswith(WENT_OUT):
        return ""
    for pattern in ID_IN_STATUS[platform]:
        found = pattern.search(cell)
        if found:
            return found.group(1)
    return ""


def account_posts(cfg, platform, since):
    """Every post on the account since that date: [{id, text, when, url}]. Read only."""
    if platform == "facebook":
        path, params = f"{cfg.v['page_id']}/published_posts", {"fields": "id,message,created_time,permalink_url"}
        text_key, time_key = "message", "created_time"
    else:
        path, params = f"{cfg.v['ig_user_id']}/media", {"fields": "id,caption,timestamp,permalink"}
        text_key, time_key = "caption", "timestamp"
    params["limit"] = 50
    out = []
    for _ in range(60):   # 3,000 posts at most
        page = graph(cfg, "GET", path, params)
        for it in page.get("data", []):
            when = parse_ts(it.get(time_key, "1970-01-01T00:00:00+0000")).astimezone(cfg.tz).date()
            url = public_link(platform, it.get("permalink_url" if platform == "facebook" else "permalink"))
            out.append({"id": str(it.get("id", "")), "text": it.get(text_key, ""), "when": when, "url": url})
        paging = page.get("paging") or {}
        after = (paging.get("cursors") or {}).get("after")
        if not after or not paging.get("next") or (out and out[-1]["when"] < since):
            break
        params["after"] = after
    return out


def match_post(cfg, platform, posts, row, day, slot_name, caption):
    """(link, how) for one row, or ('', why). An id from the status cell wins; else one same-day caption match."""
    cell = row.get(STATUS_COL[platform], "")
    pid = status_id(platform, cell)
    if pid:
        ids = {pid, f"{cfg.v['page_id']}_{pid}"} if platform == "facebook" else {pid}
        for post in posts:
            if post["id"] in ids and post["url"]:
                return post["url"], "id"
        link = permalink(cfg, platform, pid)
        if link:
            return link, "id"
    mark = handoff_mark(caption) if slot_name == "Episode" else None
    hits = {p["url"] for p in posts if p["url"] and p["when"] == day
            and (caption_match(p["text"], caption) or (mark and handoff_mark(p["text"]) == mark))}
    if len(hits) == 1:
        return hits.pop(), "date and caption"
    return "", "two or more posts match" if hits else "no post matches"


def fill_file(cfg, path, wanted, message, dry):
    """Write wanted[(date, slot, column)] = link into empty cells of one CSV, compare-and-swap."""
    for attempt in range(4):
        try:
            data, sha = gh_get_file(cfg, path)
            rows = parse_csv(data)
            head = [h.strip() for h in rows[0]]
            done = 0
            for n in range(1, len(rows)):
                if len(rows[n]) <= max(head.index("Date"), head.index("Slot")):
                    continue
                date, slot_name = rows[n][head.index("Date")].strip(), rows[n][head.index("Slot")].strip()
                for column in URL_COL.values():
                    value = wanted.get((date, slot_name, column))
                    if value and not get_cell(rows, n, column):
                        set_cell(rows, n, column, value)
                        done += 1
            if done and not dry:
                gh_put_file(cfg, path, dump_csv(rows), sha, message)
            return done
        except ApiError as e:
            if e.http in (409, 422) and attempt < 3:   # someone else committed: re-read and re-apply
                time.sleep(2 + attempt * 2)
                continue
            raise
    return 0


def fill_today(cfg, day):
    """Best effort at the end of a run: links still missing from today's posted rows, by status-cell id only."""
    if cfg.dry or not cfg.yes("status_writeback") or not cfg.gh_token:
        return
    try:
        path = f"{month_dir(day)}/schedule.csv"
        data, _ = gh_get_file(cfg, path)
        if data is None:
            return
        rows = parse_csv(data)
        head = [h.strip() for h in rows[0]]
        wanted = {}
        for r in rows[1:]:
            row = dict(zip(head, r))
            if row.get("Date", "").strip() != day.isoformat():
                continue
            for p in cfg.platforms():
                cell = row.get(STATUS_COL[p], "")
                if not row.get(URL_COL[p], "").strip() and cell.strip().upper().startswith("POSTED"):
                    link = permalink(cfg, p, status_id(p, cell))
                    if link:
                        wanted[(day.isoformat(), row.get("Slot", "").strip(), URL_COL[p])] = link
        if wanted:
            fill_file(cfg, path, wanted, f"links: {day} ({cfg.v['runner']})", False)
    except Exception as e:  # noqa: BLE001 - links are extra: never change a run's result
        log("warn", "post links not saved; `ticketpost-admin links` fills them", error=scrub(e))


def link_months(cfg, only):
    """Month folders from the site's first month to the current one."""
    if only:
        return [only]
    day, today, out = dt.date(2026, 12, 1), cfg.now().date(), []
    while day <= today:
        out.append(month_dir(day))
        day = (day.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return out


def cmd_links(cfg, a):
    """Fill missing "Facebook URL" / "Instagram URL" cells for past posts. Reads the account; posts nothing."""
    if not cfg.token or not cfg.gh_token:
        log("error", "links needs FB_PAGE_TOKEN and GH_STATUS_TOKEN")
        return EXIT_FAIL
    if a.month and not re.fullmatch(r"20\d\d/(0[1-9]|1[0-2])-[A-Z][a-z]+", a.month):
        log("error", "--month looks like 2026/12-December")
        return EXIT_USAGE
    today = cfg.now().date()
    since = dt.date(2026, 12, 1)
    report = {"dry_run": cfg.dry, "filled": {}, "unmatched": []}
    posts = {p: account_posts(cfg, p, since) for p in cfg.platforms()}
    for month in link_months(cfg, a.month):
        scheduled_episodes = set()
        for name in ("schedule.csv", "youtube.csv"):
            path = f"{month}/{name}"
            data, _ = gh_get_file(cfg, path)
            if data is None:
                continue
            rows = parse_csv(data)
            head = [h.strip() for h in rows[0]]
            wanted = {}
            for r in rows[1:]:
                row = dict(zip(head, r))
                date, slot_name = row.get("Date", "").strip(), row.get("Slot", "").strip()
                try:
                    day = dt.date.fromisoformat(date)
                except ValueError:
                    continue
                if day > today:
                    continue
                if name == "youtube.csv" and (slot_name != "Episode" or date in scheduled_episodes):
                    continue
                if name == "schedule.csv" and slot_name == "Episode":
                    scheduled_episodes.add(date)
                for p in cfg.platforms():
                    if row.get(URL_COL[p], "").strip():
                        continue
                    if name == "schedule.csv":
                        cell, caption = row.get(STATUS_COL[p], ""), row.get(CAPTION_COL[p], "")
                        if not cell.strip().upper().startswith(WENT_OUT):
                            continue
                    else:   # youtube.csv: the YouTube title carries "Episode N"
                        caption = row.get("YouTube title", "")
                    link, how = match_post(cfg, p, posts[p], row, day, slot_name, caption)
                    if link:
                        wanted[(date, slot_name, URL_COL[p])] = link
                    else:
                        report["unmatched"].append(f"{date} {slot_name} {p}: {how}")
            if wanted:
                done = fill_file(cfg, path, wanted, f"links: {month[:4]}-{month[5:7]} post addresses ({cfg.v['runner']})",
                                 cfg.dry)
                report["filled"][path] = done
    print(json.dumps(report, indent=1, ensure_ascii=False))
    return EXIT_OK


# ------------------------------------------------------------------ commands
def cmd_due(cfg, a):
    """Backup sweep (GitHub Actions or box): post every slot of today that is at least min-age old and missing."""
    now = cfg.now()
    worst = EXIT_OK
    for slot, spec in SLOTS.items():
        if slot not in cfg.listed("slots"):
            continue
        hhmm = spec[1]
        if slot in HANDOFF:
            try:
                row, hhmm = handoff_info(cfg, slot, now.date())
            except (ApiError, ValueError) as e:
                log("warn", f"schedule.csv not readable: {e}", slot=slot)
                continue
            if row is None:
                continue
        due = slot_dt(cfg, now.date(), hhmm)
        age = (now - due).total_seconds() / 60
        win_end = window_end(cfg, now.date(), slot, hhmm)
        if a.min_age_min <= age <= a.max_age_hours * 60 and now <= win_end:
            log("info", f"checking {slot} (due {hhmm} ET, {int(age)} min ago)")
            rc, summary = run_slot(cfg, slot, source="backup")
            log("info", "run finished", slot=slot, result=RESULT.get(rc, str(rc)), rc=rc)
            print(json.dumps(summary, indent=1, ensure_ascii=False))
            worst = max(worst, rc if rc != EXIT_NOT_READY else EXIT_OK)
    return worst


def cmd_status(cfg, a):
    day = dt.date.fromisoformat(a.date) if a.date else cfg.now().date()
    st = load_state(cfg).get(day.isoformat(), {})
    rows_out = []
    try:
        data, _ = gh_get_file(cfg, f"{month_dir(day)}/schedule.csv")
        rows = parse_csv(data) if data else None
    except ApiError:
        rows = None
    for slot, spec in SLOTS.items():
        rec = {"slot": slot, "name": spec[0], "time": spec[1]}
        if slot in HANDOFF:
            row = find_row(rows, day, slot)[1] if rows else None
            if row is None and slot not in cfg.listed("slots"):
                continue
            rec["time"] = row_hhmm((row or {}).get("Time (ET)", ""), spec[1])
            rec["switched_on"] = slot in cfg.listed("slots")
        content, content_err = None, None
        if a.remote and cfg.token:   # 1.0.7: read once per slot, quietly (status only reads; it never posts)
            try:
                content = load_content(cfg, slot, day, quiet=True)
                rec["media"] = content.path + (f" (carousel of {len(content.cards)})" if content.cards else "")
            except (NotReady, ApiError, ValueError) as e:
                content_err = e
        for p in PLATFORMS:
            loc = st.get(slot, {}).get(p, {})
            rec[f"{p}_local"] = f"{loc.get('state', '-')} {loc.get('id', '')}".strip()
            if rows:
                _, row, _ = find_row(rows, day, slot)
                rec[f"{p}_csv"] = (row or {}).get(STATUS_COL[p], "")[:70]
            if a.remote and cfg.token:
                try:
                    if content is None:
                        raise content_err or NotReady("no content")
                    found, how = remote_find(cfg, p, slot, day, content.captions[p],
                                             other_captions(content.rows, day, p), carousel=content.kind == "carousel")
                    rec[f"{p}_live"] = f"found ({how}) {found}" if found else "not found"
                except (NotReady, ApiError, ValueError) as e:
                    rec[f"{p}_live"] = f"unknown: {e}"
        rows_out.append(rec)
    if a.json:
        print(json.dumps({"date": day.isoformat(), "slots": rows_out}, indent=1))
    else:
        for r in rows_out:
            print(f"{r['time']} {r['name']}" + (f"   media: {r['media']}" if r.get("media") else ""))
            for p in PLATFORMS:
                bits = [f"local={r[p + '_local']}"]
                if f"{p}_csv" in r:
                    bits.append(f"csv={r[p + '_csv'] or '-'}")
                if f"{p}_live" in r:
                    bits.append(f"live={r[p + '_live']}")
                print(f"   {p:9} " + " | ".join(bits))
    return EXIT_OK


def cmd_check(cfg, a):
    ok = True

    def line(good, what, detail=""):
        nonlocal ok
        ok = ok and good
        print(f"[{'OK ' if good else 'BAD'}] {what}{(': ' + detail) if detail else ''}")

    print(f"ticketpost {VERSION} runner={cfg.v['runner']} role={cfg.v['role']} graph={cfg.v['graph_version']} "
          f"platforms={','.join(cfg.platforms())}")
    print(f"      slots={cfg.v['slots']} video_slots={cfg.v['video_slots']} claim={cfg.v['claim']} "
          f"(ttl {cfg.v['claim_ttl_minutes']} min)")
    line(bool(cfg.token), "FB_PAGE_TOKEN set")
    if cfg.token:
        try:
            p = graph(cfg, "GET", cfg.v["page_id"], {"fields": "id,name"})
            line(p.get("id") == cfg.v["page_id"], "Page", f"{p.get('name')} ({p.get('id')})")
        except ApiError as e:
            line(False, "Page", str(e))
        try:
            dbg = graph(cfg, "GET", "debug_token", {"input_token": cfg.token}).get("data", {})
            scopes = set(dbg.get("scopes", []))
            for s in ("pages_manage_posts", "pages_read_engagement", "pages_show_list", "instagram_basic",
                      "instagram_content_publish"):
                line(s in scopes, f"scope {s}")
            for s in ("pages_manage_engagement", "instagram_manage_comments"):   # 1.0.8 pinned first comment
                mark = "OK " if s in scopes else ("BAD" if cfg.yes("pinned_comment") else "-- ")
                print(f"[{mark}] scope {s} (pinned first comment{'' if cfg.yes('pinned_comment') else ', switched off'})")
            for s in ("read_insights", "instagram_manage_insights"):
                print(f"[{'OK ' if s in scopes else '-- '}] scope {s} (analytics, optional)")
            exp = dbg.get("expires_at", 0)
            line(True, "token expiry", "never" if not exp else dt.datetime.fromtimestamp(exp, dt.timezone.utc).isoformat())
            line(dbg.get("type", "PAGE") == "PAGE", "token type", dbg.get("type", "?"))
        except ApiError as e:
            print(f"[-- ] scope check unavailable ({e}); the post test will show missing permissions")
        if "instagram" in cfg.platforms():
            try:
                ig = graph(cfg, "GET", cfg.v["ig_user_id"], {"fields": "id,username"})
                line(True, "Instagram", f"@{ig.get('username')}")
                lim = graph(cfg, "GET", f"{cfg.v['ig_user_id']}/content_publishing_limit",
                            {"fields": "quota_usage,config"}).get("data", [{}])
                line(True, "Instagram publishing limit", json.dumps(lim[0] if lim else {}))
            except ApiError as e:
                line(False, "Instagram publish access", str(e))
    try:
        data, sha = gh_get_file(cfg, f"{month_dir(cfg.now().date())}/schedule.csv")
        line(data is not None, "schedule.csv readable", f"sha {str(sha)[:8]}")
    except ApiError as e:
        line(False, "schedule.csv readable", str(e))
    if cfg.yes("status_writeback"):
        if cfg.gh_token:
            try:
                r = http_json("GET", f"{cfg.v['github_api']}/repos/{cfg.v['repo']}", headers=gh_headers(cfg))
                perm = (r.get("permissions") or {}).get("push")
                line(perm is not False, "GitHub status token", "push allowed" if perm else "push not reported (fine-grained tokens may omit this)")
            except ApiError as e:
                line(False, "GitHub status token", str(e))
        else:
            print("[-- ] GH_STATUS_TOKEN not set: status goes to the box only (state.json, ntfy)")
    for s in HANDOFF:
        on = s in cfg.listed("slots")
        print(f"[{'OK ' if on else '-- '}] {SLOTS[s][0]} slot " +
              ("ON (posts rows marked 'To post')" if on else "off (nothing posted by this runner)"))
    for k in ("NEWS", "MEME", "FIX", "REEL", "EPISODE", "RECAP", "BOX"):
        print(f"[{'OK ' if os.environ.get('HC_URL_' + k) else '-- '}] Healthchecks HC_URL_{k}")
    print(f"[{'OK ' if os.environ.get('FB_NTFY_URL') else '-- '}] ntfy")
    return EXIT_OK if ok else EXIT_FAIL


def cmd_resolve(cfg, a):
    """1.0.6: David's answer to NEEDS_REVIEW / UNKNOWN for one slot + platform on THIS runner.
    --posted ID  the post is live (or David posted/skipped it by hand: use 'manual'): record POSTED, nothing is posted.
    --repost     it is not live: clear the UNKNOWN/NEEDS_REVIEW entry and status cell so the next run (or
                 `ticketpost run --slot S --platform P`) posts it behind the normal claim + live duplicate guard."""
    day = dt.date.fromisoformat(a.date) if a.date else cfg.now().date()
    p, slot = a.platform, a.slot
    with locked(cfg):
        st = load_state(cfg)
        day_st = st.setdefault(day.isoformat(), {}).setdefault(slot, {})
        prev = dict(day_st.get(p, {}))
        try:
            c = load_content(cfg, slot, day)
        except (NotReady, ApiError, ValueError) as e:
            log("error", f"resolve: cannot read the schedule row: {e}", slot=slot)
            return EXIT_FAIL
        if a.posted:
            pid = re.sub(r"[^A-Za-z0-9_.:-]", "", a.posted)[:60] or "manual"
            entry = {"state": "POSTED", "id": pid, "kind": "resolved", "at": cfg.now().isoformat(timespec="seconds"),
                     "at_local": local_time(cfg), "by": cfg.v["runner"], "source": "resolve"}
        else:
            if prev.get("state") not in ("UNKNOWN", "NEEDS_REVIEW", "PENDING", "FAILED", None):
                log("error", f"resolve --repost: local state is {prev.get('state')}; nothing to clear", slot=slot)
                return EXIT_USAGE
            entry = {"state": "CLEAR"}
        res = {"slot": slot, "date": day.isoformat(), "platform": p, "was": prev.get("state"),
               "now": "POSTED" if a.posted else "cleared (next run may post)", "dry_run": cfg.dry}
        if cfg.dry:
            print(json.dumps(res, indent=1))
            return EXIT_OK
        if a.posted:
            day_st[p] = entry
        else:
            day_st.pop(p, None)
        save_state(cfg, st)
        res["writeback"] = writeback(cfg, c, {p: entry})
        if a.posted:   # 1.0.8: a post resolved as live gets its first comment like any confirmed post
            calerts = first_comments(cfg, c, day_st, {p: entry}, [p], res)
            save_state(cfg, st)
            comment_alert(cfg, SLOTS[slot][0], day, calerts)
        write_status(cfg, st, {"resolve": res})
        log("info", f"resolve {slot} {p}: {res['now']}", slot=slot)
        print(json.dumps(res, indent=1))
    return EXIT_OK


REQ_RE = re.compile(r"^slot=(news|meme|fix|reel|episode|recap) dry=([01])(?: platform=(facebook|instagram|both))?$")


def cmd_request_run(cfg, a):
    """Runs one request from the claudeops wrapper. Strictly validated; real posts only for TODAY's slots whose time has
    already passed (catch-up), never early, always behind the duplicate guard."""
    path = a.request_file
    res = {"at": cfg.now().isoformat(timespec="seconds"), "ok": False}
    try:
        with open(path, encoding="ascii") as fh:
            line = fh.read(200).strip().splitlines()[0] if os.path.getsize(path) else ""
    except (OSError, UnicodeDecodeError, IndexError):
        line = ""
    m = REQ_RE.match(line)
    if not m:
        res["error"] = "invalid request"
        rc = EXIT_USAGE
    else:
        slot, dry, plat = m.group(1), m.group(2) == "1", m.group(3) or "both"
        cfg.dry = dry
        res.update({"slot": slot, "dry_run": dry, "platform": plat})
        due = slot_dt(cfg, cfg.now().date(), SLOTS[slot][1])
        if not dry and slot not in HANDOFF and cfg.now() < due:
            res["error"] = f"{slot} is due at {SLOTS[slot][1]} ET; requests can only catch up a missed slot"
            rc = EXIT_USAGE
        else:
            plats = cfg.platforms() if plat == "both" else [plat]
            rc, summary = run_slot(cfg, slot, platforms=plats, source="request")
            res.update({"ok": rc == EXIT_OK, "exit": rc, "summary": summary})
    res_path = os.path.join(cfg.v["state_dir"], "last-request.json")
    with contextlib.suppress(OSError):
        with open(res_path + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)
        os.replace(res_path + ".tmp", res_path)
        os.chmod(res_path, 0o644)
    print(json.dumps(res, indent=1))
    return rc


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ticketpost", description="Ticket Closed daily poster (Graph API)")
    ap.add_argument("--conf", default=os.environ.get("TP_CONF", DEFAULT_CONF))
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--slot", required=True, choices=list(SLOTS))
    r.add_argument("--date")
    r.add_argument("--platform", choices=["facebook", "instagram", "both"], default="both")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--allow-early", action="store_true")
    d = sub.add_parser("due")
    d.add_argument("--min-age-min", type=int, default=40)
    d.add_argument("--max-age-hours", type=float, default=6)
    d.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("status")
    s.add_argument("--date")
    s.add_argument("--json", action="store_true")
    s.add_argument("--remote", action="store_true")
    sub.add_parser("check")
    lk = sub.add_parser("links")
    lk.add_argument("--month")
    lk.add_argument("--dry-run", action="store_true")
    q = sub.add_parser("request-run")
    q.add_argument("--request-file", default="/var/lib/ticket-post-req/request")
    sub.add_parser("heartbeat")
    sub.add_parser("version")
    rv = sub.add_parser("resolve")
    rv.add_argument("--slot", required=True, choices=list(SLOTS))
    rv.add_argument("--platform", required=True, choices=list(PLATFORMS))
    rv.add_argument("--date")
    g = rv.add_mutually_exclusive_group(required=True)
    g.add_argument("--posted", metavar="POST_ID")
    g.add_argument("--repost", action="store_true")
    rv.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    cfg = Cfg(a.conf, dry=getattr(a, "dry_run", False))
    # correlation id: TP_RUN_ID, else systemd's per-start INVOCATION_ID (journalctl _SYSTEMD_INVOCATION_ID=...),
    # else the GitHub Actions run id, else random
    rid = (os.environ.get("TP_RUN_ID") or os.environ.get("INVOCATION_ID", "")[:12]
           or ("gh" + os.environ["GITHUB_RUN_ID"] if os.environ.get("GITHUB_RUN_ID") else ""))
    LOGCTX.update(run=rid if re.fullmatch(r"[A-Za-z0-9._-]{1,40}", rid) else os.urandom(4).hex(),
                  runner=cfg.v["runner"], op=a.cmd)
    try:
        if a.cmd == "run":
            day = dt.date.fromisoformat(a.date) if a.date else None
            plats = cfg.platforms() if a.platform == "both" else [a.platform]
            rc, summary = run_slot(cfg, a.slot, day, plats, a.allow_early, source="manual" if sys.stdin.isatty() else "timer")
            log("info", "run finished", slot=a.slot, result=RESULT.get(rc, str(rc)), rc=rc)
            print(json.dumps(summary, indent=1, ensure_ascii=False))
            return rc
        if a.cmd == "due":
            return cmd_due(cfg, a)
        if a.cmd == "status":
            return cmd_status(cfg, a)
        if a.cmd == "check":
            return cmd_check(cfg, a)
        if a.cmd == "links":
            return cmd_links(cfg, a)
        if a.cmd == "request-run":
            return cmd_request_run(cfg, a)
        if a.cmd == "resolve":
            return cmd_resolve(cfg, a)
        if a.cmd == "heartbeat":
            hc_ping(cfg, "box", "", f"ticketpost {VERSION} alive {cfg.now().isoformat(timespec='seconds')}")
            return EXIT_OK
        if a.cmd == "version":
            print(VERSION)
            return EXIT_OK
    except KeyboardInterrupt:
        return EXIT_FAIL
    except Exception as e:  # noqa: BLE001 - last-resort guard: never dump a traceback that could hold a URL with a token
        log("error", f"unexpected {e.__class__.__name__}: {scrub(e)}")
        return EXIT_FAIL
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
