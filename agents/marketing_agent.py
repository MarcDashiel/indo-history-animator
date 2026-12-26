"""
Marketing, Growth & SEO Packaging Agent (`agents/marketing_agent.py`)
Powered by `msitarzewski/agency-agents` personas:
  - marketing-tiktok-strategist.md
  - marketing-video-optimization-specialist.md
  - marketing-growth-hacker.md

Plus live Mojok.co YouTube ("JASMERAH") RSS topic discovery!
"""

import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERSONAS_DIR = os.path.join(ROOT_DIR, "agents", "agency_personas")

# Mojok.co (@mojokdotco) YouTube channel ID
MOJOK_CHANNEL_ID = "UC1rS0Z-EY6_zztfn1YO051g"


def _load_persona_excerpt(filename, max_chars=900):
    p = os.path.join(PERSONAS_DIR, filename)
    if os.path.exists(p):
        with open(p, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()[:max_chars]
    return ""


def fetch_mojok_jasmerah_titles(channel_id=None, max_items=12):
    """Fetches recent JASMERAH / Indonesian history titles from Mojok.co's public YouTube RSS feed."""
    cid = channel_id or MOJOK_CHANNEL_ID
    rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
    try:
        req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        titles = []
        for entry in root.findall("atom:entry", ns):
            t_el = entry.find("atom:title", ns)
            if t_el is not None and t_el.text:
                title = t_el.text.strip()
                # Prioritize JASMERAH & history episodes
                if any(k in title.lower() for k in ("jasmerah", "sejarah", "soekarno", "hatta", "belanda", "kerajaan", "pahlawan", "nusantara")):
                    titles.append(title)
        return titles[:max_items]
    except Exception as e:
        print(f"[MarketingAgent] Mojok.co RSS fetch skipped ({e})", flush=True)
        return []


def generate_viral_packaging(topic, storyboard, genai_text_fn):
    """
    Uses agency-agents TikTok/YouTube growth personas to generate:
      - High-CTR YouTube Shorts title
      - Engagement-driving description with comment-bait question + content-specific hashtags
      - SEO tags array
      - TikTok viral caption with content-specific hashtags
    """
    tiktok_persona = _load_persona_excerpt("marketing-tiktok-strategist.md", 600)
    video_opt_persona = _load_persona_excerpt("marketing-video-optimization-specialist.md", 600)
    narration = " ".join(b.get("narration", "") for b in storyboard.get("beats", []))[:900]

    prompt = f"""Kamu adalah gabungan TikTok Strategist & YouTube Video Optimization Specialist (dari agency-agents) untuk channel fun-fact sejarah Indonesia "Jas Merah".
Referensi strategi:
{tiktok_persona}
{video_opt_persona}

Topik: {topic}
Judul awal: {storyboard.get('title', '')}
Ringkasan narasi: {narration}

Tugas: Optimasi packaging agar video TEMBUS di atas 1.000+ views (tinggi CTR, memancing komentar, dan SEO tepat sasaran):
1. `youtube_title`: Judul super bikin penasaran (<= 75 karakter, Bahasa Indonesia santai).
2. `content_hashtags`: 6-8 hashtag SPESIFIK sesuai isi video (contoh untuk Soekarno arsitek: ["#soekarno", "#arsitek", "#presiden", "#bandung", "#bengkulu", "#itb"]; WAJIB relevan langsung dengan tokoh/tempat/objek di cerita!).
3. `comment_question`: 1 pertanyaan singkat pancingan komentar di deskripsi (contoh: "Baru tahu atau udah pernah denger fakta ini? Komen di bawah!").
4. `seo_tags`: 10-12 keyword SEO tanpa tanda # (gabungan spesifik topik + sejarah Indonesia).

Keluarkan HANYA JSON valid tanpa markdown:
{{"youtube_title": "...", "content_hashtags": ["#tag1", "#tag2"], "comment_question": "...", "seo_tags": ["kw1", "kw2"]}}"""

    core_hashtags = ["#sejarahindonesia", "#funfactsejarah", "#faktaunik", "#jasmerah", "#shorts"]
    try:
        raw = genai_text_fn(prompt)
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            pkg = json.loads(m.group(0))
            yt_title = str(pkg.get("youtube_title") or storyboard.get("title", topic))[:95]
            c_tags = [
                ("#" + re.sub(r"[^a-zA-Z0-9]", "", str(h))).lower()
                for h in pkg.get("content_hashtags", [])
                if re.sub(r"[^a-zA-Z0-9]", "", str(h))
            ]
            # Deduplicate while preserving specific content hashtags FIRST!
            all_hashtags = []
            for h in c_tags + core_hashtags:
                if h not in all_hashtags:
                    all_hashtags.append(h)
            q = str(pkg.get("comment_question") or "Baru tahu fakta sejarah ini? Tulis pendapatmu di komentar!").strip()
            yt_desc = f"{yt_title}\n\n{q}\n\n{' '.join(all_hashtags[:12])}"
            seo_tags = [str(x).strip().lstrip("#") for x in pkg.get("seo_tags", []) if str(x).strip()]
            for h in all_hashtags:
                clean_h = h.lstrip("#")
                if clean_h not in seo_tags:
                    seo_tags.append(clean_h)
            return {
                "youtube_title": yt_title,
                "youtube_description": yt_desc,
                "youtube_tags": seo_tags[:15],
                "tiktok_caption": f"{yt_title} {q} {' '.join(all_hashtags[:10])}"[:2200],
            }
    except Exception as e:
        print(f"[MarketingAgent] Packaging fallback ({e})", flush=True)

    fallback_title = storyboard.get("title", topic)[:95]
    return {
        "youtube_title": fallback_title,
        "youtube_description": f"{fallback_title}\n\nBaru tahu fakta sejarah ini? Komen di bawah!\n\n{' '.join(core_hashtags)}",
        "youtube_tags": [h.lstrip("#") for h in core_hashtags],
        "tiktok_caption": f"{fallback_title} {' '.join(core_hashtags)}",
    }
