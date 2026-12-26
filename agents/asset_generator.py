"""
Per-Episode Asset Generator Agent (`agents/asset_generator.py`):
Ensures EVERY episode displays the REAL, historically & gender-accurate figure/artifact
(never reusing Tan Malaka for Kartini or unrelated heroes!).

How it works (100% free & works headless on Ubuntu GitHub Actions):
1. Searches Indonesian Wikipedia (`id.wikipedia.org`) & English Wikipedia (`en.wikipedia.org`)
   for the episode's `wiki_queries` (e.g. "Kartini", "Ki Hajar Dewantara", "Jenderal Soedirman", "Seulawah").
2. Downloads the authentic public-domain historical portrait/photo from Wikimedia Commons.
3. Styles it into a crisp `@surutsejenak` / Historia.ID editorial archival Polaroid paper-cutout PNG:
   - Warm archival contrast & slight documentary sepia grading
   - Clean off-white paper sticker border + translucent tape strip at top
   - Bold bottom archival nameplate (`R.A. KARTINI`, `KI HAJAR DEWANTARA`, etc.)
   - Transparent RGBA canvas ready for direct compositing in `motion_engine_v3.py`!
"""

import io
import json
import os
import re
import urllib.parse
import urllib.request
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_BEBAS = os.path.join(ROOT_DIR, "assets", "fonts", "BebasNeue-Regular.ttf")
LINUX_DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
WIN_ARIAL = r"C:\Windows\Fonts\arialbd.ttf"
UA = "IndoHistoryAnimator/2.0 (https://github.com/MarcDashiel/indo-history-animator)"


def _get_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_bytes(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def find_wikipedia_image(query):
    """Searches id.wikipedia.org then en.wikipedia.org and returns (image_url, page_title) or (None, None)."""
    for lang in ("id", "en"):
        # 1. Search for best matching article title
        search_url = (
            f"https://{lang}.wikipedia.org/w/api.php?"
            + urllib.parse.urlencode({
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": 3,
                "format": "json",
            })
        )
        try:
            res = _get_json(search_url)
            hits = res.get("query", {}).get("search", [])
        except Exception:
            hits = []

        for hit in hits:
            title = hit.get("title", "")
            if not title:
                continue
            sum_url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title.replace(' ', '_'))}"
            try:
                sdata = _get_json(sum_url)
                img_obj = sdata.get("originalimage") or sdata.get("thumbnail") or {}
                src = img_obj.get("source", "")
                if src and not src.lower().endswith(".svg") and "flag_of" not in src.lower():
                    return src, title
            except Exception:
                continue
    return None, None


def load_label_font(size=38):
    for p in (FONT_BEBAS, WIN_ARIAL, LINUX_DEJAVU):
        if os.path.exists(p):
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def build_archival_card_png(img_bytes, label_text, out_png):
    """Converts a historical portrait/photo into a stylized 2.5D archival Polaroid cutout PNG (RGBA)."""
    raw = Image.open(io.BytesIO(img_bytes)).convert("RGB")

    # Fit cleanly into a portrait archival frame (520 x 620)
    photo_w, photo_h = 520, 600
    photo = ImageOps.fit(raw, (photo_w, photo_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.25))

    # Warm documentary editorial grade (rich contrast + subtle warm parchment tint)
    photo = ImageEnhance.Contrast(photo).enhance(1.18)
    photo = ImageEnhance.Color(photo).enhance(0.72)
    warm = Image.new("RGB", photo.size, (242, 224, 192))
    photo = Image.blend(photo, warm, 0.14)

    # Polaroid / torn archival paper card canvas with top tape space
    border = 24
    bottom_bar = 96
    tape_head = 36
    card_w = photo_w + border * 2
    card_h = photo_h + border + bottom_bar

    canvas = Image.new("RGBA", (card_w + 20, card_h + tape_head + 20), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # Warm cream archival card body
    cx0, cy0 = 10, tape_head
    draw.rounded_rectangle(
        (cx0, cy0, cx0 + card_w, cy0 + card_h),
        radius=12,
        fill=(242, 236, 222, 255),
        outline=(255, 255, 255, 255),
        width=4,
    )

    # Paste historical photo inside crisp dark inner border
    px0, py0 = cx0 + border, cy0 + border
    draw.rectangle((px0 - 3, py0 - 3, px0 + photo_w + 3, py0 + photo_h + 3), fill=(26, 22, 18, 255))
    canvas.paste(photo, (px0, py0))

    # Subtle vintage masking tape strip holding top of card
    tape_w, tape_h = 170, 44
    tx0 = cx0 + (card_w - tape_w) // 2
    ty0 = cy0 - 20
    draw.rectangle((tx0, ty0, tx0 + tape_w, ty0 + tape_h), fill=(225, 205, 155, 195), outline=(195, 175, 125, 210), width=2)

    # Nameplate text on bottom cream margin
    clean_label = re.sub(r"\s+", " ", label_text.strip()).upper()[:26]
    font = load_label_font(44)
    bb = font.getbbox(clean_label)
    lw = bb[2] - bb[0]
    while lw > photo_w - 20 and font.size > 24:
        font = load_label_font(font.size - 3)
        bb = font.getbbox(clean_label)
        lw = bb[2] - bb[0]
    lx = cx0 + (card_w - lw) // 2
    ly = py0 + photo_h + (bottom_bar - (bb[3] - bb[1])) // 2 - 6
    draw.text((lx, ly), clean_label, font=font, fill=(24, 22, 20, 255))

    # Red archival stamp dot on corner
    draw.ellipse((cx0 + card_w - 46, cy0 + card_h - 46, cx0 + card_w - 24, cy0 + card_h - 24), fill=(215, 42, 36, 230))

    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    canvas.save(out_png, "PNG")
    return out_png


def prepare_episode_assets(storyboard, work_dir):
    """
    Fetches & generates episode-specific archival portrait PNGs for `storyboard['wiki_portraits']`
    and writes their absolute file paths into `storyboard['custom_actors']` so `motion_engine_v3.py`
    displays the EXACT real historical person/artifact for this episode!
    """
    assets_dir = os.path.join(work_dir, "episode_assets")
    os.makedirs(assets_dir, exist_ok=True)
    custom_actors = storyboard.setdefault("custom_actors", {})

    for spec in storyboard.get("wiki_portraits", []):
        actor_key = spec.get("actor_key", "").strip()
        query = spec.get("query", "").strip()
        label = spec.get("label", query).strip()
        if not actor_key or not query:
            continue
        out_png = os.path.join(assets_dir, f"{actor_key}.png")
        if os.path.exists(out_png) and os.path.getsize(out_png) > 5000:
            custom_actors[actor_key] = out_png
            continue
        print(f"[AssetAgent] Fetching real historical portrait for '{query}'...", flush=True)
        img_url, page_title = find_wikipedia_image(query)
        if img_url:
            try:
                raw_bytes = _get_bytes(img_url)
                build_archival_card_png(raw_bytes, label or page_title, out_png)
                custom_actors[actor_key] = out_png
                print(f"[AssetAgent] Built archival cutout: {out_png} (from {page_title})", flush=True)
            except Exception as e:
                print(f"[AssetAgent] Failed to process portrait for '{query}': {e}", flush=True)
        else:
            print(f"[AssetAgent] No Wikimedia portrait found for '{query}'", flush=True)

    return custom_actors
