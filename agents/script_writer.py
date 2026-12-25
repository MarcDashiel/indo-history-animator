"""
Script writer: turns a one-line topic into a verified v6-style storyboard using the free Gemini API
(gemini-helium + Google Search grounding). Needs gemini_api_key in config.json or GEMINI_API_KEY.
"""

import json
import os
import re
import urllib.request

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"

ACTORS = ["tan_malaka", "officer", "historian", "sukarno"]
STAGES = ["dual_graves", "gunung_wilis", "archive_hall"]
CAMERAS = ["zoom_in_fast", "pan_left_closeup", "push_in_hero", "pan_right_tension", "pull_back_slow", "zoom_in_center"]

PROMPT = """Kamu penulis naskah TikTok sejarah Indonesia gaya fun-fact (bukan horor, bukan kaku).
Topik: {topic}

Riset dengan Google Search. Pakai HANYA fakta yang kamu temukan di sumber kredibel (tanggal, nama, tempat harus akurat).
Kalau satu klaim tidak bisa diverifikasi, jangan dipakai.

Tulis naskah 7-9 beat (total sekitar 55-70 detik dibaca), bahasa Indonesia santai seperti ngobrol:
- Beat 0 = hook clickbait yang jujur (curiosity gap, jangan bohong).
- Beat terakhir = teaser fakta berikutnya + ajakan kepoin profil.
- Setiap beat 2 kalimat pendek (segments), kata sehari-hari (nggak, banget, ternyata).

Keluarkan HANYA JSON valid, tanpa markdown, dengan skema:
{{"id": "slug_pendek", "title": "...", "top_header": "FUN FACT SEJARAH  •  FAKTA UNIK NUSANTARA", "sources": ["url", ...],
 "beats": [{{"id": 0, "stage": one of {stages}, "subheadline": "HURUF BESAR <=34 char", "headline": "HURUF BESAR <=20 char",
 "headline_color": "gold|white|red", "sfx": "pop_ding|whoosh_pop", "camera": one of {cams},
 "characters": [{{"actor": one of {actors}, "pos": "left|center|right", "scale": 0.8, "enter": "bottom|left|right|none"}}],
 "highlights": ["kata kunci"], "segments": [{{"text": "...", "emotion": "excited|punch|fast_story|serious", "pause_after": 0.1}}]}}]}}
Aktor tersedia hanya sebagai peran visual generik: tan_malaka=tokoh pria berpeci, officer=perwira tentara 1940an, historian=sejarawan berkacamata, sukarno=tokoh berseragam putih. Pakai characters [] kalau tidak ada yang cocok."""


def load_key():
    with open(os.path.join(ROOT_DIR, "config.json"), "r", encoding="utf-8") as f:
        cfg = json.load(f)
    return cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")


def write_storyboard(topic, out_path, model="gemini-helium"):
    import time
    import urllib.error
    key = load_key()
    if not key:
        raise RuntimeError("No Gemini API key configured")
    attempts = [
        ("gemini-3.5-flash-lite", False),
        ("gemini-3.1-flash-lite", False),
        (model, False),
    ]
    last_err = None
    data = None
    for m_name, use_search in attempts:
        body = {
            "model": m_name,
            "input": PROMPT.format(topic=topic, stages=STAGES, cams=CAMERAS, actors=ACTORS),
        }
        if use_search:
            body["tools"] = [{"type": "google_search"}]
        try:
            print(f"[script_writer] Writing with {m_name} (search={use_search})...", flush=True)
            req = urllib.request.Request(URL, data=json.dumps(body).encode("utf-8"), method="POST",
                                         headers={"Content-Type": "application/json", "x-goog-api-key": key})
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            last_err = e
            print(f"[script_writer] {m_name} HTTP {e.code}, trying fallback...", flush=True)
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2)
                continue
            raise
    if data is None:
        raise last_err
    text = ""
    for step in data.get("steps", []):
        if step.get("type") == "model_output":
            for c in step.get("content", []) or []:
                if c.get("type") == "text":
                    text += c.get("text", "")
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise RuntimeError("Model returned no JSON")
    sb = json.loads(m.group(0))
    validate(sb)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(sb, f, indent=2, ensure_ascii=False)
    return sb


def validate(sb):
    assert sb.get("beats"), "no beats"
    for b in sb["beats"]:
        assert b["stage"] in STAGES, f"bad stage {b['stage']}"
        assert b["segments"], "empty segments"
        b.setdefault("camera", "zoom_in_fast")
        b["characters"] = [c for c in b.get("characters", []) if c.get("actor") in ACTORS]
        b.setdefault("sfx", "whoosh_pop")
        b.setdefault("highlights", [])
    sb.setdefault("top_header", "FUN FACT SEJARAH  •  FAKTA UNIK NUSANTARA")
