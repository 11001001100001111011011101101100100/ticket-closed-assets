# TikTok caption notes — avoid Community Guidelines removals

## Incident (2026-12-24)
The Dec 24 Daily News video (OpenWrt uhttpd flaw, posted 6:33 AM ET, verified live)
was removed by TikTok later that morning for Community Guidelines. The caption spelled
out exploit mechanics: "run commands as root without logging in", "CVSS 9.8",
"anyone who can reach a router's web interface". TikTok automation appears to read
defensive security news with attack-mechanics wording as hacking content.
Appeal submitted 2026-12-24 (blank web form, no text field), DENIED 2026-12-25. Video stays removed; do not repost.
Do NOT repost removed content — re-uploads escalate strikes.

## Rule changes for TikTok captions (Daily News especially)
1. Lead with the fix, not the flaw. First line = what to do / that it is patched.
   Example: "Update OpenWrt to 25.12.7 — it fixes a serious router web-interface flaw."
2. Soften attack mechanics in the TikTok caption: avoid "run commands as root",
   "without logging in", "anyone can", exploit steps, CVSS scores in the caption.
   Say "a serious security flaw in the web interface" instead. Keep technical
   detail for Facebook/Instagram captions if wanted — TikTok caption is separate
   (tiktok.csv column) and can be shorter/safer.
3. Keep defensive framing explicit: "patched", "update to X", "limit access to
   trusted hosts", "protect your router". Education/awareness wording helps appeals.
4. No instructions that could be read as how-to-attack, even in passing. No
   payloads, endpoints, parameters, or bypass steps in caption or on-screen text.
5. Hashtags: keep #CyberSecurity if desired, but it is not required; do not stack
   hacking-adjacent tags (#Hacking, #Exploit, #RootAccess — never use these).
6. On-screen card text counts too — apply the same softening to headline/hook text
   rendered in the video for security stories.
7. If a story is primarily an unpatched exploit with no fix available, consider
   skipping it for TikTok or reframing entirely around mitigation.

## If a removal happens again
- Appeal once with defensive-education framing; do not repost the same video/caption.
- Update the tiktok.csv row status to "Removed by TikTok <date> (appeal pending)"
  and record the appeal outcome when known.
