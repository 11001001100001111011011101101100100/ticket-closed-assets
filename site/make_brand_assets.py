"""
ScriptName: make_brand_assets.py | Author: David | CreatedDate: 12/30/2026 | LastModified: 12/30/2026 | Version: 1.2
Description: Draw the website's 1200x630 share image, favicon set, header art and tagline in the Direction B look.
             Reuses the drawing helpers and v2 cast cutouts in tools/news_direction_b.py. Writes only to site/static/.
Tags: ticket-closed, static-site, open-graph, favicon | Requires: Python 3.9+, Pillow | RemoteExecution: No | GUIIntegration: No

[SYNAPSE]
{"ScriptName":"make_brand_assets.py",
 "Category":"Web",
 "Inputs":[],
 "Outputs":["site/static/img/og-share.jpg","site/static/img/masthead.png","site/static/img/tagline.png","site/static/img/header-bg.jpg","site/static/favicon.ico","site/static/favicon-32.png","site/static/apple-touch-icon.png"],
 "Async":false,
 "Parallel":false,
 "PSVersion":"n/a (Python)",
 "GUIReady":false}
[/SYNAPSE]
"""
import json
import logging
import sys
from pathlib import Path

from PIL import Image, ImageChops

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
sys.path.insert(0, str(ROOT / "tools"))
import news_direction_b as look  # noqa: E402  (needs the path above)

log = logging.getLogger("make_brand_assets")
ICON_BG = (18, 20, 28)  # #12141C


def share_image(dest):
    img = look.background(1200, 630)
    # cast on the right, bottom aligned: Chad behind, David in front
    for who, mood, height, left in (("chad", "calm", 540, 928), ("david", "calm", 505, 612)):
        art = look.cut(who, mood)
        art = art.resize((int(art.width * height / art.height), height), Image.LANCZOS)
        img.paste(art, (left, 630 - height), art)
    # stacked masthead on the left
    look.text(img, 44, 62, "TICKET CLOSED:", 90, look.WHITE, stroke=2, shadow=7)
    look.text(img, 44, 150, "IT MEMES", 160, look.GREEN, stroke=3, shadow=8)
    look.brush(img, 36, 620, 345, 18)
    look.text(img, 48, 395, "CHAD VS. DAVID", 72, look.WHITE, stroke=3, shadow=5)
    look.text(img, 50, 482, "A new episode every morning", 40, look.SUB, look.SEMI, shadow=3)
    look.text(img, 50, 540, "Fix of the Day  //  Daily News", 40, look.SUB, look.SEMI, shadow=3)
    img.convert("RGB").save(dest, "JPEG", quality=88, optimize=True)


def header_art(folder):
    """Stacked masthead (transparent, 2x size) and the streaked navy strip behind the header."""
    art = Image.new("RGBA", (900, 290), (0, 0, 0, 0))
    art.alpha_composite(look.sprite("TICKET CLOSED:", 92, look.WHITE, stroke=2, shadow=6), (0, 0))
    art.alpha_composite(look.sprite("IT MEMES", 158, look.GREEN, stroke=3, shadow=8), (0, 82))
    look.brush(art, 4, 610, 254, 16)
    art.crop(art.getbbox()).save(folder / "img" / "masthead.png", optimize=True)
    look.background(1600, 320).convert("RGB").save(folder / "img" / "header-bg.jpg", "JPEG", quality=82, optimize=True)
    # tagline: its own picture so phones can show it wider than the name
    line = look.sprite("TICKET CLOSED. SANITY NOT RESTORED.", 48, look.WHITE, stroke=2, shadow=4)
    line.crop(line.getbbox()).save(folder / "img" / "tagline.png", optimize=True)


def icons(folder):
    logo = Image.open(ROOT / "tools" / "ticket_closed_logo.png").convert("RGBA")
    logo = logo.crop(logo.getbbox())

    # The logo's small text is unreadable at tab size, so the tab icons use only its green check.
    r, g, b, a = logo.split()
    green = ImageChops.multiply(ImageChops.multiply(r.point(lambda v: 255 if v < 120 else 0),
                                                    g.point(lambda v: 255 if v > 150 else 0)),
                                ImageChops.multiply(b.point(lambda v: 255 if v < 150 else 0),
                                                    a.point(lambda v: 255 if v > 200 else 0)))
    mark = logo.crop(green.getbbox())

    def square(size, pad, source):
        tile = Image.new("RGBA", (size, size), ICON_BG + (255,))
        inner = size - pad * 2
        scale = inner / max(source.size)
        art = source.resize((max(1, round(source.width * scale)), max(1, round(source.height * scale))), Image.LANCZOS)
        tile.paste(art, ((size - art.width) // 2, (size - art.height) // 2), art)
        return tile.convert("RGB")

    square(180, 14, logo).save(folder / "apple-touch-icon.png")
    square(32, 2, mark).save(folder / "favicon-32.png")
    square(48, 3, mark).save(folder / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stderr)
    static = SITE / "static"
    try:
        (static / "img").mkdir(parents=True, exist_ok=True)
        share_image(static / "img" / "og-share.jpg")
        header_art(static)
        icons(static)
    except (OSError, ValueError) as error:
        log.error("asset build failed: %s", error)
        return 1
    print(json.dumps({str(p.relative_to(static)): p.stat().st_size for p in sorted(static.rglob("*")) if p.is_file()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
