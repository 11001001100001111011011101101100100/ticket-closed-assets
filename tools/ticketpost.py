#!/usr/bin/env python3
"""
ScriptName: ticketpost.py
Author: David
CreatedDate: 12/07/2026
LastModified: 12/14/2026
Version: 1.0.5
Description: Posts the four daily Ticket Closed slots (6 AM news, 12 PM meme, 2 PM fix, 8 PM Reel) to the Facebook Page
             and Instagram via Graph API v26.0, from the public assets repo (schedule.csv + raw URLs). Duplicate guard
             (local state + live Graph check), status write-back to schedule.csv, Healthchecks.io pings, ntfy alerts.
Tags: facebook, instagram, graph-api, posting, hermesbox, github-actions, healthchecks
Requires: Python 3.8+ standard library only (Linux box or GitHub Actions runner)
RemoteExecution: Yes (systemd timers on HermesBox; GitHub Actions backup)
GUIIntegration: No (status.json is GUI/agent friendly)

Secrets come ONLY from the environment (systemd EnvironmentFile / Actions secrets) and are never printed:
  FB_PAGE_TOKEN      Page access token (needs pages_manage_posts + instagram_content_publish to post)
  GH_STATUS_TOKEN    GitHub token with contents:write on the assets repo (optional; status write-back)
  HC_URL_NEWS / HC_URL_MEME / HC_URL_FIX / HC_URL_REEL / HC_URL_BOX   Healthchecks.io ping URLs (optional)
  FB_NTFY_URL / FB_NTFY_TOKEN   ntfy topic (optional, shared with fbreplies)

Commands:
  run --slot news|meme|fix|reel [--dry-run] [--platform facebook|instagram|both] [--date YYYY-MM-DD] [--allow-early]
  due [--min-age-min 40] [--max-age-hours 6] [--dry-run]    post every slot that is past due and missing (backup mode)
  status [--date] [--json] [--remote]                        read-only view of today's slots
  check                                                      token / repo / Healthchecks configuration check, posts nothing
  request-run                                                run the request file written by ticketpost-request (claudeops)
  heartbeat                                                  ping HC_URL_BOX (box alive)
Reel covers (1.0.3): if daily-reel/YYYY-MM-DD_reel_cover.jpg exists on the repo, Instagram gets it as cover_url and
  Facebook gets it as the preferred thumbnail (POST /{video_id}/thumbnails) after the Reel publishes. A cover problem
  never fails or repeats a post: Instagram retries once without the cover, Facebook keeps the auto thumbnail.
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

VERSION = "1.0.5"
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
}
SLOTS = {
    # key: (CSV Slot name, HH:MM ET, folder, media suffix, txt suffix, kind, (window start, window end) for the time-window guard)
    "news": ("Daily News", "06:00", "daily-news", "_news.jpg", "_news.txt", "photo", ("04:00", "11:00")),
    "meme": ("Photo meme", "12:00", "daily-meme", "_meme.jpg", "_meme.txt", "photo", ("11:00", "13:45")),
    "fix": ("Fix of the Day", "14:00", "daily-fix", "_fix.jpg", "_fix.txt", "photo", ("13:45", "18:00")),
    "reel": ("Reel", "20:00", "daily-reel", "_reel.mp4", "_reel.txt", "reel", ("18:00", "23:59")),
}
PLATFORMS = ("facebook", "instagram")
STATUS_COL = {"facebook": "Facebook status", "instagram": "Instagram status"}
CAPTION_COL = {"facebook": "Facebook caption", "instagram": "Instagram caption"}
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


def log(level, msg, **kv):
    rec = {"ts": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "level": level, "msg": scrub(msg)}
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
                         ("TP_ROLE", "role"), ("TP_SLOTS", "slots")):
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
    def __init__(self, http, code, sub, msg, transient=False):
        super().__init__(msg)
        self.http, self.code, self.sub, self.msg, self.transient = http, code, sub, msg, transient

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
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        err = {}
        with contextlib.suppress(Exception):
            j = json.loads(e.read().decode("utf-8"))
            err = j.get("error", j) if isinstance(j, dict) else {}
        if not isinstance(err, dict):
            err = {"message": str(err)}
        raise ApiError(e.code, err.get("code"), err.get("error_subcode"), str(err.get("message", "HTTP error"))[:300],
                       transient=e.code >= 500 or err.get("is_transient") is True or err.get("code") in (1, 2, 4, 17, 32, 613))
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ApiError(0, None, None, f"network error: {e.__class__.__name__}", transient=True)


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


def head(url, timeout=30):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": f"ticketpost/{VERSION}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), int(r.headers.get("Content-Length") or 0)
    except urllib.error.HTTPError as e:
        return e.code, "", 0
    except (urllib.error.URLError, TimeoutError, OSError):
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
    try:
        j = http_json("GET", url, params={"ref": cfg.v["branch"]}, headers=gh_headers(cfg), timeout=30)
    except ApiError as e:
        if e.http == 404:
            return None, None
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


class NotReady(Exception):
    pass


def load_content(cfg, slot, day):
    name, _, folder, msuf, tsuf, _, _ = SLOTS[slot]
    csv_path = f"{month_dir(day)}/schedule.csv"
    data, sha = gh_get_file(cfg, csv_path)
    if data is None:
        raise NotReady(f"{csv_path} not found")
    rows = parse_csv(data)
    row_n, row, idx = find_row(rows, day, slot)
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
    return Content(slot, day, path, cfg.raw_url(path), caps, row_n, sha, rows, idx, csv_path, row)


def check_media(cfg, c):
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


def in_window(cfg, when, day, slot):
    loc = when.astimezone(cfg.tz)
    if loc.date() != day:
        return False
    a, b = SLOTS[slot][6]
    return slot_dt(cfg, day, a) <= loc <= slot_dt(cfg, day, b)


def remote_find(cfg, platform, slot, day, caption):
    """Return (id, how) if today's post for this slot is already on the platform, else (None, None). Raises on API errors
    (callers fail CLOSED: no post when we cannot check).
    1.0.4/1.0.5: news, meme and fix count BOTH kinds (card photo or video Reel), so the card is never posted after the
    video (or the other way round).
    The reel slot ignores a time-window-only hit inside the fix window, where a fix video now can sit."""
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
        if "photo" in kinds:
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
            if window_ok(when) and not window_hit:
                window_hit = pid
    else:
        items = graph(cfg, "GET", f"{cfg.v['ig_user_id']}/media",
                      {"fields": "id,caption,timestamp,media_type,media_product_type", "limit": 30}).get("data", [])
        for it in items:
            is_reel = it.get("media_product_type") == "REELS" or it.get("media_type") == "VIDEO"
            is_photo = not is_reel and it.get("media_type") in ("IMAGE", None)
            if not ((is_reel and "reel" in kinds) or (is_photo and "photo" in kinds)):
                continue
            when = parse_ts(it.get("timestamp", "1970-01-01T00:00:00+0000"))
            if when.astimezone(cfg.tz).date() != day:
                continue
            if caption_match(it.get("caption", ""), caption):
                return it.get("id"), "caption"
            if window_ok(when) and not window_hit:
                window_hit = it.get("id")
    if window_hit:
        return window_hit, "time-window"   # same type posted in this slot's window today: treat as posted (fail safe)
    return None, None


# ------------------------------------------------------------------ publishing
def fb_photo(cfg, c):
    r = graph(cfg, "POST", f"{cfg.v['page_id']}/photos",
              {"url": c.url, "caption": c.captions["facebook"], "published": "true"}, timeout=120)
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
    fin = graph(cfg, "POST", f"{cfg.v['page_id']}/video_reels",
                {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                 "description": c.captions["facebook"]}, timeout=120)
    if not fin.get("success", False) and not fin.get("post_id"):
        raise ApiError(0, None, None, "reel publish not confirmed")
    c.fb_video_id = vid
    return fin.get("post_id") or vid


def fb_video_fallback(cfg, c):
    r = graph(cfg, "POST", f"{cfg.v['page_id']}/videos",
              {"file_url": c.url, "description": c.captions["facebook"], "published": "true"}, timeout=300)
    c.fb_video_id = r.get("id")
    return r.get("id")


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
    deadline = time.time() + cfg.i("ig_poll_max_seconds")
    status = ""
    while time.time() < deadline:
        status = graph(cfg, "GET", container, {"fields": "status_code"}).get("status_code", "")
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            raise ApiError(0, None, None, f"instagram container {status}")
        time.sleep(cfg.i("ig_poll_seconds"))
    if status != "FINISHED":
        raise ApiError(0, None, None, f"instagram container not ready in time ({status or 'no status'})", transient=True)
    r = graph(cfg, "POST", f"{cfg.v['ig_user_id']}/media_publish", {"creation_id": container}, timeout=120)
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
    if platform == "facebook":
        if kind == "photo":
            return fb_photo(cfg, c), "photo"
        try:
            res = fb_reel(cfg, c), "reel"
        except ApiError as e:
            # Fall back to a normal video post ONLY when the Reel was refused up front (permission/unsupported),
            # never after a possibly-successful publish (that could double-post).
            if cfg.yes("reel_fb_fallback_video") and e.http in (400, 403) and getattr(e, "phase", "") == "start":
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
def status_text(cfg, entry):
    if entry.get("state") == "POSTED":
        return f"POSTED {entry['at_local']} via {cfg.v['runner']} Graph API ({entry['kind']} id {entry['id']})"
    if entry.get("state") == "FAILED":   # 1.0.5: replaces our own claim so other runners don't wait for the TTL
        return f"FAILED {entry.get('at_local', '')} via {cfg.v['runner']}: {str(entry.get('error', ''))[:120]}"
    return None


# ------------------------------------------------------------------ 1.0.5 cross-runner claim in schedule.csv
CLAIM_RE = re.compile(r"^POSTING since (\S+) via (\S+)")


def claim_state(cfg, cell):
    """('posted', None) | ('claimed', runner) for a fresh claim by ANOTHER runner | ('free', None)."""
    cur = (cell or "").strip()
    if cur.upper().startswith("POSTED"):
        return "posted", None
    m = CLAIM_RE.match(cur)
    if m and m.group(2) != cfg.v["runner"]:
        with contextlib.suppress(ValueError):
            age = (cfg.now() - dt.datetime.fromisoformat(m.group(1))).total_seconds() / 60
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


def writeback(cfg, c, results):
    if cfg.dry or not cfg.yes("status_writeback") or not cfg.gh_token or c.row_n is None:
        return "skipped"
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
                col = idx.get(STATUS_COL[p])
                if txt is None or col is None:
                    continue
                cur = rows[n][col] if col < len(rows[n]) else ""
                if cur.strip().upper().startswith("POSTED"):
                    continue   # never overwrite an existing POSTED record
                if entry.get("state") == "FAILED":
                    m = CLAIM_RE.match(cur.strip())
                    if not (m and m.group(2) == cfg.v["runner"]):
                        continue   # FAILED only replaces OUR OWN claim, never other text
                while len(rows[n]) <= col:
                    rows[n].append("")
                rows[n][col] = txt
                changed = True
            if not changed:
                return "nothing to change"
            gh_put_file(cfg, c.csv_path, dump_csv(rows), sha,
                        f"status: {c.day} {SLOTS[c.slot][0]} {'/'.join(sorted({e.get('state', '').lower() for e in results.values()}))} ({cfg.v['runner']})")
            return "written"
        except ApiError as e:
            if e.http in (409, 422) and attempt < 3:   # someone else committed: re-read and re-apply
                time.sleep(3 + attempt * 3)
                continue
            log("warn", "status write-back failed", error=str(e))
            return f"failed: {e.http}"
    return "failed: conflicts"


# ------------------------------------------------------------------ run one slot
def run_slot(cfg, slot, day=None, platforms=None, allow_early=False, source="timer"):
    day = day or cfg.now().date()
    platforms = platforms or cfg.platforms()
    name, hhmm = SLOTS[slot][0], SLOTS[slot][1]
    due = slot_dt(cfg, day, hhmm)
    summary = {"slot": slot, "date": day.isoformat(), "source": source, "dry_run": cfg.dry, "platforms": {}}
    if slot not in cfg.listed("slots"):
        log("info", f"{name} is switched off on this runner (slots = {cfg.v['slots']}): nothing posted", slot=slot)
        summary["error"] = "slot switched off"
        return EXIT_OK, summary
    if not cfg.dry:
        if day != cfg.now().date():
            log("error", "real posts are allowed for today's slots only", slot=slot, date=day.isoformat())
            return EXIT_USAGE, summary
        if not allow_early and cfg.now() < due - dt.timedelta(minutes=cfg.i("early_minutes")):
            log("error", f"{name} is due at {hhmm} ET; refusing to post early", slot=slot)
            return EXIT_USAGE, summary
        if not cfg.token:
            log("error", "FB_PAGE_TOKEN is empty: nothing posted")
            return EXIT_FAIL, summary
        win_end = slot_dt(cfg, day, SLOTS[slot][6][1])
        if cfg.now() > win_end:
            # Posting after the slot's window would confuse the time-window duplicate guard of the next slot.
            log("error", f"{name} window closed at {SLOTS[slot][6][1]} ET; not posting late", slot=slot)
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
        except NotReady as e:
            log("warn", f"not ready: {e}", slot=slot)
            summary["error"] = f"not ready: {e}"
            write_status(cfg, st, summary)
            return EXIT_NOT_READY, summary
        except (ApiError, ValueError) as e:
            log("error", f"content check failed: {e}", slot=slot)
            summary["error"] = str(e)
            hc_ping(cfg, slot, "fail", f"{name} {day}: content check failed: {e}")
            notify(cfg, f"Ticket Closed: {name} NOT posted", f"{day} {name}: content check failed: {scrub(e)}", "warning")
            write_status(cfg, st, summary)
            return EXIT_FAIL, summary
        results, failures, todo, deferred = {}, [], [], []
        # Pass 1: guard every platform (local state, caption, csv POSTED, live Graph)
        for p in platforms:
            prev = day_st.get(p, {})
            if prev.get("state") in ("POSTED", "ALREADY"):
                results[p] = prev
                summary["platforms"][p] = f"already done ({prev.get('state').lower()}, id {prev.get('id')})"
                continue
            probs = check_caption(p, c.captions[p])
            if probs:
                failures.append(f"{p}: caption {', '.join(probs)}")
                summary["platforms"][p] = "caption problem: " + ", ".join(probs)
                continue
            try:
                found, how = (remote_find(cfg, p, slot, day, c.captions[p]) if cfg.token else (None, None))
            except ApiError as e:
                failures.append(f"{p}: duplicate check failed ({e})")
                summary["platforms"][p] = f"duplicate check failed, not posted: {e}"
                continue
            if found:
                entry = {"state": "ALREADY", "id": found, "how": how, "at": cfg.now().isoformat(timespec="seconds")}
                day_st[p] = entry
                results[p] = entry
                summary["platforms"][p] = f"already on {p} ({how}, id {found})"
                if how == "time-window":
                    notify(cfg, f"Ticket Closed: check {name} on {p}",
                           f"{day} {name}: a post of the same type exists in this slot's window but the caption differs. "
                           f"Not posting again (id {found}). Check it in the app.", "eyes")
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
                summary["platforms"][p] = f"DRY RUN ({cfg.v['role']}): would claim + post {c.kind} {c.path}" + (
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
                day_st[p] = {"state": "PENDING", "ts": time.time()}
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
                    summary["platforms"][p] = f"POSTED ({kind} id {pid})" + (
                        f", cover: {entry['cover']}" if entry.get("cover") else "")
                    log("info", f"posted {name} to {p}", slot=slot, id=pid)
                except ApiError as e:
                    day_st[p] = {"state": "FAILED" if not e.transient else "PENDING", "ts": time.time(),
                                 "error": str(e)[:200]}
                    if not e.transient:
                        # a definite refusal: release our claim so the backup can try (transient = keep the claim)
                        results[p] = {"state": "FAILED", "error": str(e)[:120],
                                      "at_local": cfg.now().strftime("%Y-%m-%d %I:%M %p ET")}
                    failures.append(f"{p}: {e}")
                    summary["platforms"][p] = f"FAILED: {e}"
                    log("error", f"post to {p} failed", slot=slot, error=str(e))
                save_state(cfg, st)
        summary["writeback"] = writeback(cfg, c, {p: r for p, r in results.items() if r.get("state") in ("POSTED", "FAILED")})
        save_state(cfg, st)
        write_status(cfg, st, summary)
    lines = [f"{p}: {v}" for p, v in summary["platforms"].items()]
    if deferred and not failures:
        log("info", "another runner holds the claim; this run retries later", slot=slot, platforms=",".join(deferred))
        return EXIT_NOT_READY, summary
    if failures:
        hc_ping(cfg, slot, "fail", f"{name} {day}\n" + "\n".join(lines))
        notify(cfg, f"Ticket Closed: {name} problem", f"{day} {name} ({cfg.v['runner']})\n" + "\n".join(lines), "warning")
        return EXIT_FAIL, summary
    hc_ping(cfg, slot, "", f"{name} {day} ok ({cfg.v['runner']})\n" + "\n".join(lines))
    if any(r.get("state") == "POSTED" and r.get("source") == source for r in results.values()):
        notify(cfg, f"Ticket Closed: {name} posted", f"{day} {name} via {cfg.v['runner']}\n" + "\n".join(lines))
    return EXIT_OK, summary


# ------------------------------------------------------------------ commands
def cmd_due(cfg, a):
    """Backup sweep (GitHub Actions or box): post every slot of today that is at least min-age old and missing."""
    now = cfg.now()
    worst = EXIT_OK
    for slot, spec in SLOTS.items():
        if slot not in cfg.listed("slots"):
            continue
        due = slot_dt(cfg, now.date(), spec[1])
        age = (now - due).total_seconds() / 60
        win_end = slot_dt(cfg, now.date(), spec[6][1])
        if a.min_age_min <= age <= a.max_age_hours * 60 and now <= win_end:
            log("info", f"checking {slot} (due {spec[1]} ET, {int(age)} min ago)")
            rc, summary = run_slot(cfg, slot, source="backup")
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
        for p in PLATFORMS:
            loc = st.get(slot, {}).get(p, {})
            rec[f"{p}_local"] = f"{loc.get('state', '-')} {loc.get('id', '')}".strip()
            if rows:
                _, row, _ = find_row(rows, day, slot)
                rec[f"{p}_csv"] = (row or {}).get(STATUS_COL[p], "")[:70]
            if a.remote and cfg.token:
                try:
                    c = load_content(cfg, slot, day)
                    found, how = remote_find(cfg, p, slot, day, c.captions[p])
                    rec[f"{p}_live"] = f"found ({how}) {found}" if found else "not found"
                except (NotReady, ApiError, ValueError) as e:
                    rec[f"{p}_live"] = f"unknown: {e}"
        rows_out.append(rec)
    if a.json:
        print(json.dumps({"date": day.isoformat(), "slots": rows_out}, indent=1))
    else:
        for r in rows_out:
            print(f"{r['time']} {r['name']}")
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
    for k in ("NEWS", "MEME", "FIX", "REEL", "BOX"):
        print(f"[{'OK ' if os.environ.get('HC_URL_' + k) else '-- '}] Healthchecks HC_URL_{k}")
    print(f"[{'OK ' if os.environ.get('FB_NTFY_URL') else '-- '}] ntfy")
    return EXIT_OK if ok else EXIT_FAIL


REQ_RE = re.compile(r"^slot=(news|meme|fix|reel) dry=([01])(?: platform=(facebook|instagram|both))?$")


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
        if not dry and cfg.now() < due:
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
    q = sub.add_parser("request-run")
    q.add_argument("--request-file", default="/var/lib/ticket-post-req/request")
    sub.add_parser("heartbeat")
    sub.add_parser("version")
    a = ap.parse_args(argv)
    cfg = Cfg(a.conf, dry=getattr(a, "dry_run", False))
    try:
        if a.cmd == "run":
            day = dt.date.fromisoformat(a.date) if a.date else None
            plats = cfg.platforms() if a.platform == "both" else [a.platform]
            rc, summary = run_slot(cfg, a.slot, day, plats, a.allow_early, source="manual" if sys.stdin.isatty() else "timer")
            print(json.dumps(summary, indent=1, ensure_ascii=False))
            return rc
        if a.cmd == "due":
            return cmd_due(cfg, a)
        if a.cmd == "status":
            return cmd_status(cfg, a)
        if a.cmd == "check":
            return cmd_check(cfg, a)
        if a.cmd == "request-run":
            return cmd_request_run(cfg, a)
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
