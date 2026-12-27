#!/usr/bin/env python3
"""
ScriptName: fetch_video.py
Author: David
CreatedDate: 12/27/2026
LastModified: 12/27/2026
Version: 1.0
Description: Turns a text link file into the episode or recap video in ticket-closed-assets. Muse can only push UTF-8
             text, so it pushes <year>/<MM-Month>/daily-episode/<date>_episode.mp4.url (or _recap) holding an https
             download link; this downloads it, checks it is an MP4 under the size limit (and matches the optional
             sha256), saves the .mp4 next to it and removes the link file. Run by fetch-video.yml. Posts nothing.
Tags: ticket-closed, video, github-actions, media
Requires: Python 3.9+ standard library only
RemoteExecution: Yes (GitHub Actions runner)
GUIIntegration: No (JSON result on stdout)

Link file:
  line 1            https download link (Google Drive and Dropbox share links are converted to direct downloads)
  sha256: <64 hex>  optional
On failure the link file stays and <name>.mp4.url.error says why. Exit codes: 0 ok, 1 a download failed, 2 usage.
"""
import argparse
import hashlib
import ipaddress
import json
import os
import re
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request

VERSION = "1.0"
NAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_(episode|recap)\.mp4\.url$")
DIR_RE = re.compile(r"^\d{4}/\d{2}-[A-Za-z]+/daily-episode$")
MAX_BYTES = 95 * 1024 * 1024        # GitHub refuses files over 100 MB


class FetchError(Exception):
    pass


def direct_url(url):
    u = urllib.parse.urlparse(url)
    host = (u.hostname or "").lower()
    if host == "drive.google.com":
        m = re.match(r"^/file/d/([A-Za-z0-9_-]+)", u.path)
        fid = m.group(1) if m else urllib.parse.parse_qs(u.query).get("id", [""])[0]
        if re.fullmatch(r"[A-Za-z0-9_-]+", fid or ""):
            return f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"
    if host in ("dropbox.com", "www.dropbox.com"):
        q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query) if k != "dl"] + [("dl", "1")]
        return urllib.parse.urlunparse(u._replace(query=urllib.parse.urlencode(q)))
    return url


def check_url(url):
    """https to a public address only (tests set FETCH_TEST_ALLOW_HTTP=1 for a local server)."""
    u = urllib.parse.urlparse(url)
    if os.environ.get("FETCH_TEST_ALLOW_HTTP") == "1" and u.hostname == "127.0.0.1":
        return
    if u.scheme != "https" or not u.hostname or u.username:
        raise FetchError("the link must be a plain https:// address")
    try:
        infos = socket.getaddrinfo(u.hostname, u.port or 443, type=socket.SOCK_STREAM)
    except OSError:
        raise FetchError("the link's host name does not resolve") from None
    if not all(ipaddress.ip_address(i[4][0]).is_global for i in infos):
        raise FetchError("the link's host is not a public address")


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def parse_link(text):
    lines = [x.strip() for x in text.replace("\ufeff", "").splitlines() if x.strip()]
    if not lines:
        raise FetchError("the link file is empty")
    want = ""
    for line in lines[1:]:
        m = re.fullmatch(r"sha256:\s*([0-9a-fA-F]{64})", line)
        if not m:
            raise FetchError("only a link and an optional 'sha256: <hex>' line are allowed")
        want = m.group(1).lower()
    return lines[0], want


def download(url, dest, max_bytes):
    """Stream to dest; returns (size, sha256). The link is never printed (it may carry a token)."""
    url = direct_url(url)
    check_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": f"fetch_video/{VERSION}"})
    h, size, first = hashlib.sha256(), 0, b""
    try:
        with urllib.request.build_opener(SafeRedirect).open(req, timeout=120) as r, open(dest, "wb") as out:
            while True:
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                if len(first) < 12:
                    first += chunk[:12 - len(first)]
                size += len(chunk)
                if size > max_bytes:
                    raise FetchError(f"the file is larger than {max_bytes // 1048576} MB")
                h.update(chunk)
                out.write(chunk)
            length = r.headers.get("Content-Length")
    except urllib.error.HTTPError as e:
        raise FetchError(f"the download answered HTTP {e.code}") from None
    except (urllib.error.URLError, OSError) as e:
        raise FetchError(f"the download failed ({e.__class__.__name__})") from None
    if length and length.isdigit() and int(length) != size:
        raise FetchError(f"the download stopped early ({size} of {length} bytes)")
    if first[4:8] != b"ftyp":
        raise FetchError("the link did not return an MP4 (a sign-in or preview page?)")
    return size, h.hexdigest()


def process(root, rel, max_bytes):
    path = os.path.join(root, rel)
    target = path[:-len(".url")]
    res = {"file": rel[:-len(".url")]}
    if os.path.exists(target):
        os.remove(path)
        res.update(ok=True, note="video already there; link file removed, nothing replaced")
        return res
    part = target + ".part"
    try:
        with open(path, encoding="utf-8") as fh:
            url, want = parse_link(fh.read(4096))
        size, digest = download(url, part, max_bytes)
        if want and want != digest:
            raise FetchError("sha256 does not match")
        os.replace(part, target)
        os.remove(path)
        res.update(ok=True, bytes=size, sha256=digest)
    except (FetchError, UnicodeDecodeError, ValueError) as e:
        res.update(ok=False, error=str(e))
        with open(path + ".error", "w", encoding="utf-8") as fh:
            fh.write(f"{e}\nFix the link file and push it again.\n")
    finally:
        if os.path.exists(part):
            os.remove(part)
    if res.get("ok") and os.path.exists(path + ".error"):
        os.remove(path + ".error")
    return res


def find_links(root):
    out = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git" and not os.path.islink(os.path.join(folder, d))]
        rel = os.path.relpath(folder, root).replace(os.sep, "/")
        if DIR_RE.match(rel):
            out += [f"{rel}/{f}" for f in sorted(files)
                    if NAME_RE.match(f) and not os.path.islink(os.path.join(folder, f))]
    return sorted(out)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="fetch_video")
    ap.add_argument("--root", default=".")
    ap.add_argument("--max-mb", type=int, default=MAX_BYTES // 1048576)
    a = ap.parse_args(argv)
    results = [process(a.root, rel, a.max_mb * 1048576) for rel in find_links(a.root)]
    print(json.dumps({"version": VERSION, "results": results}, indent=1))
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
