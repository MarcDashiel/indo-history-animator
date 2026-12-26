"""
Headless Daily Cloud Runner v2 for GitHub Actions (ubuntu-latest):
- Full Multi-Agent Pipeline with STRICT QA Checking Gate before any upload:
  1. Topic Researcher Agent  -> Auto-researches unique untold Indonesian history topics (never repeats `data/state.json`)
  2. Script Director Agent   -> Writes upbeat 7-8 beat fun-fact storyboard + specifies exact Wikimedia portraits & matching stages
  3. Asset Generator Agent   -> Downloads REAL public-domain historical portraits from Indonesian Wikipedia/Wikimedia Commons
                                and turns them into stylized 2.5D archival Polaroid cutouts (ZERO cross-episode Tan Malaka reuse!)
  4. Voiceover & Sync Agent  -> 1-call Gemini 3.8 TTS (`Puck`) + exact `gemini-transcribe-1` word alignment (NO robotic Edge-TTS!)
  5. Motion Graphics Agent   -> Renders 1080x1920 @ 30fps with dynamic per-episode assets & Linux DejaVu/BebasNeue fonts
  6. QA Checking Agent       -> HARD-BLOCKS upload unless natural Gemini TTS, clean caption sync, gender/character accuracy,
                                and Gemini Vision frame inspection ALL PASS!
  7. Upload Agent            -> Schedules on YouTube (`09:00`, `13:00`, `17:00`, `21:00` GMT+8 tomorrow) + TikTok Inbox
"""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENTS_DIR = os.path.join(ROOT, "agents")
sys.path.insert(0, AGENTS_DIR)

STATE_PATH = os.path.join(ROOT, "data", "state.json")
TOPICS_PATH = os.path.join(ROOT, "topics.json")
YT_TOKEN_PATH = os.path.join(ROOT, "secrets", "youtube_token.json")
SLOTS_GMT8 = ["09:00", "13:00", "17:00", "21:00"]

STAGES = ["colonial_study", "maritime_nusantara", "archive_hall", "dual_graves", "gunung_wilis"]
BUILTIN_ACTORS = ["kartini", "scholar", "historian", "officer", "sukarno", "tan_malaka"]
CAMERAS = ["zoom_in_fast", "pan_left_closeup", "push_in_hero", "pan_right_tension", "pull_back_slow", "zoom_in_center"]


def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def genai_text(prompt, models=("gemini-helium", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite")):
    from google import genai
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key and os.path.exists(os.path.join(ROOT, "config.json")):
        api_key = load_json(os.path.join(ROOT, "config.json"), {}).get("gemini_api_key", "")
    client = genai.Client(api_key=api_key)
    last_err = None
    for m in models:
        try:
            print(f"[cloud] Calling {m} via google-genai SDK...", flush=True)
            resp = client.interactions.create(model=m, input=prompt)
            if resp.output_text:
                return resp.output_text
        except Exception as e:
            last_err = e
            print(f"[cloud] {m} skipped ({e})", flush=True)
    raise RuntimeError(f"All Gemini text models failed: {last_err}")


def auto_refill_topics(topics_data, processed_slugs, needed):
    import marketing_agent
    existing = set(processed_slugs) | {q["slug"] for q in topics_data.get("queue", [])}
    mojok_titles = marketing_agent.fetch_mojok_jasmerah_titles()
    mojok_hint = ""
    if mojok_titles:
        mojok_hint = f"\nInspirasi terbaru dari Mojok.co (JASMERAH): {mojok_titles[:6]}\n"
    prompt = (
        f"Berikan {needed + 4} ide topik FUN FACT sejarah Indonesia yang UNIK, JARANG DIKETAHUI, "
        f"dan bukan materi buku teks standar (hindari Proklamasi 1945 / Rengasdengklok umum). "
        f"{mojok_hint}"
        f"JANGAN PERNAH mengulang slug berikut: {sorted(existing)}\n"
        f'Keluarkan HANYA JSON array valid tanpa markdown: [{{"slug": "snake_case_unik", "topic": "kalimat topik spesifik"}}]'
    )
    raw = genai_text(prompt)
    m = re.search(r"\[.*\]", raw, re.S)
    if not m:
        return
    added = 0
    for it in json.loads(m.group(0)):
        slug = re.sub(r"[^a-z0-9_]", "_", str(it.get("slug", "")).lower()).strip("_")
        topic = str(it.get("topic", "")).strip()
        if slug and topic and slug not in existing:
            topics_data["queue"].append({"slug": slug, "topic": topic})
            existing.add(slug)
            added += 1
    if added:
        save_json(TOPICS_PATH, topics_data)
        print(f"[cloud] Auto-researched {added} brand-new unique topics.", flush=True)


def write_storyboard_cloud(slug, topic, out_path):
    prompt = f"""Kamu penulis naskah TikTok/Shorts sejarah Indonesia gaya FUN FACT seru & santai (bukan horor, bukan kaku).
Topik: {topic}
Slug: {slug}

Tulis naskah 7-8 beat (total ~55-70 detik dibaca), bahasa Indonesia santai seperti ngobrol:
- Beat 0 = hook clickbait yang jujur (curiosity gap).
- Beat terakhir = teaser fakta unik sejarah lainnya + ajakan kepoin profil.
- Setiap beat 2 kalimat pendek (`segments`), kata sehari-hari (nggak, banget, ternyata).

ATURAN KARAKTER & VISUAL (WAJIB DIPATUHI — MAIN CHAR & SIDE CHAR HARUS UNIK SESUAI CERITA!):
1. WAJIB isi `wiki_portraits` dengan **2 sampai 3 tokoh/objek sejarah ASLI** yang spesifik untuk cerita ini — mencakup **tokoh utama (`ep_main`)** DAN **tokoh sampingan / artefak / tempat nyata (`ep_side_1`, `ep_side_2`)** agar diunduh foto arsip aslinya dari Wikipedia/Wikimedia!
   - Contoh untuk Ki Hajar Dewantara: `ep_main` ("Ki Hajar Dewantara"), `ep_side_1` ("Tiga Serangkai" atau "Ernest Douwes Dekker"), `ep_side_2` ("Taman Siswa").
   - Contoh untuk Pesawat Seulawah: `ep_main` ("Seulawah RI-001"), `ep_side_1` ("Soekarno"), `ep_side_2` ("Aceh" atau "Dakota DC-3").
   - Contoh untuk Bendera Pusaka: `ep_main` ("Fatmawati"), `ep_side_1` ("Bendera Pusaka"), `ep_side_2` ("Proklamasi Kemerdekaan Indonesia").
2. Gunakan `ep_main`, `ep_side_1`, dan `ep_side_2` di seluruh beat! JANGAN asal copy-paste karakter kartun generik yang sama antar episode!
3. ATURAN KHUSUS AKTOR KARTUN BAWAAN (hanya boleh dipakai jika tokohnya BENAR-BENAR disebut di cerita):
   - `"tan_malaka"` HANYA boleh jika cerita menyebut Tan Malaka.
   - `"kartini"` HANYA boleh jika cerita menyebut R.A. Kartini.
   - `"sukarno"` HANYA boleh jika cerita menyebut Soekarno/Sukarno.
   - DILARANG memakai `"scholar"`, `"historian"`, atau `"officer"` sebagai pengganti tokoh nyata yang punya foto arsip di `wiki_portraits`!
4. Pilih `stage` yang paling cocok dengan cerita:
   - `colonial_study` (ruang tulis kolonial / surat / pendidikan / pers)
   - `maritime_nusantara` (kapal / kerajaan maritim / Sriwijaya / Majapahit / Pulau Run / pelayaran)
   - `archive_hall` (museum / arsip / sejarah modern / politik / diplomasi / uang ORI / bendera)
   - `gunung_wilis` (hutan / gerilya / perang / radio rimba raya / Jenderal Soedirman / Bung Tomo)
   - `dual_graves` (khusus kisah makam)

Keluarkan HANYA JSON valid tanpa markdown:
{{"id": "{slug}", "title": "...", "top_header": "FUN FACT SEJARAH  •  FAKTA UNIK NUSANTARA",
 "wiki_portraits": [
   {{"actor_key": "ep_main", "query": "Nama Tokoh/Objek Utama di Wikipedia Indonesia", "label": "NAMA UTAMA"}},
   {{"actor_key": "ep_side_1", "query": "Nama Tokoh Sampingan / Artefak di Wikipedia Indonesia", "label": "NAMA SAMPINGAN"}},
   {{"actor_key": "ep_side_2", "query": "Nama Lokasi / Objek Sejarah Terkait di Wikipedia Indonesia", "label": "OBJEK TERKAIT"}}
 ],
 "beats": [{{"id": 0, "stage": "colonial_study|maritime_nusantara|archive_hall|gunung_wilis|dual_graves",
 "subheadline": "HURUF BESAR <=34 char", "headline": "HURUF BESAR <=20 char",
 "headline_color": "gold|white|red", "sfx": "pop_ding|whoosh_pop",
 "camera": "zoom_in_fast|pan_left_closeup|push_in_hero|pan_right_tension|pull_back_slow|zoom_in_center",
 "characters": [{{"actor": "ep_main", "pos": "center|left|right", "scale": 0.78, "enter": "bottom|left|right|none"}}],
 "highlights": ["kata kunci"],
 "segments": [{{"text": "...", "emotion": "excited|punch|fast_story|serious", "pause_after": 0.1}}]}}]}}"""
    raw = genai_text(prompt)
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise RuntimeError("No JSON storyboard returned")
    sb = json.loads(m.group(0))
    sb.setdefault("wiki_portraits", [])
    custom_keys = [w["actor_key"] for w in sb["wiki_portraits"] if w.get("actor_key")]
    primary_custom = custom_keys[0] if custom_keys else None
    allowed_actors = set(BUILTIN_ACTORS) | set(custom_keys)
    full_story_low = (f"{slug} {topic} " + " ".join(
        s.get("text", "") for b in sb.get("beats", []) for s in b.get("segments", [])
    )).lower()

    for i, b in enumerate(sb["beats"]):
        b["id"] = i
        if b.get("stage") not in STAGES:
            b["stage"] = "archive_hall"
        if b.get("camera") not in CAMERAS:
            b["camera"] = "zoom_in_fast"
        clean_chars = []
        for c in b.get("characters", []):
            act = c.get("actor")
            # Hard guard: named historical cartoons ONLY allowed if explicitly mentioned in story!
            if act == "tan_malaka" and "tan malaka" not in full_story_low and "tan_malaka" not in full_story_low:
                act = primary_custom
            elif act == "kartini" and "kartini" not in full_story_low:
                act = primary_custom
            elif act == "sukarno" and "sukarno" not in full_story_low and "soekarno" not in full_story_low:
                act = primary_custom
            if act and act in allowed_actors:
                c["actor"] = act
                clean_chars.append(c)
        b["characters"] = clean_chars
        b.setdefault("sfx", "whoosh_pop")
        b.setdefault("highlights", [])
    sb.setdefault("top_header", "FUN FACT SEJARAH  •  FAKTA UNIK NUSANTARA")
    save_json(out_path, sb)
    return sb


def upload_youtube_scheduled(video_path, title, publish_at, description=None, tags=None):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    token_path = YT_TOKEN_PATH
    if not os.path.exists(token_path):
        alt = os.path.join(ROOT, "secrets", "youtube_token_indo_history.json")
        if os.path.exists(alt):
            token_path = alt
    if not os.path.exists(token_path):
        raise RuntimeError(f"Missing {YT_TOKEN_PATH} — check YT_TOKEN_JSON GitHub Secret.")
    creds = Credentials.from_authorized_user_file(token_path, ["https://www.googleapis.com/auth/youtube.upload"])
    yt = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": title[:100],
            "description": description or "Fakta unik sejarah Indonesia yang jarang diajarin di sekolah! #sejarahindonesia #funfactsejarah #faktaunik #shorts",
            "tags": tags or ["sejarahindonesia", "funfactsejarah", "sejarahunik", "faktaunik", "shorts"],
            "categoryId": "27",
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    resp = yt.videos().insert(part="snippet,status", body=body, media_body=media).execute()
    vid_id = resp.get("id")
    print(f"[cloud] YouTube scheduled for {publish_at}: https://youtube.com/shorts/{vid_id}", flush=True)
    return vid_id


def produce_one_episode(slug, topic, publish_at, out_mp4, skip_upload=False, preset_storyboard=None):
    import asset_generator
    import audio_engine_v7 as v7
    import align_captions_v7
    import qa_checker

    work = os.path.join(ROOT, "output", "work", slug)
    os.makedirs(work, exist_ok=True)
    sb_path = os.path.join(work, "storyboard.json")

    if preset_storyboard and os.path.exists(preset_storyboard):
        sb = load_json(preset_storyboard, {})
        save_json(sb_path, sb)
    else:
        sb = write_storyboard_cloud(slug, topic, sb_path)

    # 1. Asset Generator Agent -> Real episode-specific historical portraits!
    custom_actors = asset_generator.prepare_episode_assets(sb, work)
    sb["custom_actors"] = custom_actors
    save_json(sb_path, sb)

    # 2. Voiceover Agent -> STRICT Gemini 3.8 TTS ONLY (NO silent robotic Edge-TTS downgrade!)
    v7.prepare(sb_path, work)
    synced_path = os.path.join(work, "synced_v7.json")
    exact_path = os.path.join(work, "synced_v7_exact.json")
    align_captions_v7.align_storyboard(synced_path, os.path.join(work, "audio", "vo_full.wav"), exact_path)

    # Ensure custom_actors persists into exact synced JSON
    synced_sb = load_json(exact_path, {})
    synced_sb["custom_actors"] = custom_actors
    save_json(exact_path, synced_sb)

    # 3. Render 1080x1920 @ 30fps
    audio_path = os.path.join(work, "audio", "master_audio.m4a")
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    subprocess.run(
        [sys.executable, "-u", os.path.join(AGENTS_DIR, "motion_engine_v3.py"),
         "--synced", exact_path, "--audio", audio_path, "--out", out_mp4],
        check=True,
    )

    # 4. MANDATORY QA CHECKING AGENT GATE (HARD-BLOCKS UPLOAD ON FAIL!)
    qa = qa_checker.run_qa(slug, topic, exact_path, out_mp4, work)
    if qa["verdict"] != "PASS":
        raise RuntimeError(f"QA CHECKING AGENT BLOCKED UPLOAD for '{slug}': {qa['errors']}")

    if skip_upload:
        return None, None, qa

    # 5. Marketing & SEO Packaging Agent (agency-agents viral title, comment-bait, content-specific hashtags!)
    import marketing_agent
    pkg = marketing_agent.generate_viral_packaging(topic, synced_sb, genai_text)
    print(f"[MarketingAgent] Title: {pkg['youtube_title']} | Tags: {pkg['youtube_tags'][:6]}", flush=True)

    # 6. Upload Agent (YouTube Scheduled + TikTok Inbox)
    vid_id = upload_youtube_scheduled(
        out_mp4,
        pkg["youtube_title"],
        publish_at,
        description=pkg["youtube_description"],
        tags=pkg["youtube_tags"],
    )
    tt_pub_id = None
    tt_creds = os.path.join(ROOT, "secrets", "tiktok_credentials_indo_history.json")
    if os.path.exists(tt_creds) and os.path.getsize(tt_creds) > 20:
        try:
            import upload_youtube_tiktok as uyt
            tt_pub_id = uyt.upload_tiktok(out_mp4, pkg["tiktok_caption"], uyt.load_cfg())
        except Exception as tte:
            print(f"[cloud] TikTok upload warning ({tte})", flush=True)
    return vid_id, tt_pub_id, qa


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=4)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    count = max(1, min(args.count, len(SLOTS_GMT8)))

    state = load_json(STATE_PATH, {"processed_slugs": [], "uploaded_history": []})
    topics = load_json(TOPICS_PATH, {"queue": [], "done": []})
    done_set = set(state.get("processed_slugs", [])) | set(topics.get("done", []))

    pending = [q for q in topics.get("queue", []) if q["slug"] not in done_set]
    if len(pending) < count and not args.dry_run:
        auto_refill_topics(topics, done_set, count - len(pending))
        pending = [q for q in topics.get("queue", []) if q["slug"] not in done_set]
    pending = pending[:count]

    now_gmt8 = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))
    tomorrow = (now_gmt8.date() + datetime.timedelta(days=1)).isoformat()
    out_day = os.path.join(ROOT, "output", "cloud", now_gmt8.date().isoformat())
    os.makedirs(out_day, exist_ok=True)

    print(f"[cloud] Planning {len(pending)} unique Shorts for {tomorrow} (GMT+8)", flush=True)
    for idx, item in enumerate(pending):
        slug = item["slug"]
        publish_at = f"{tomorrow}T{SLOTS_GMT8[idx]}:00+08:00"
        print(f"[cloud] ({idx + 1}/{len(pending)}) {slug} -> {publish_at}", flush=True)
        if args.dry_run:
            continue

        final_mp4 = os.path.join(out_day, f"{idx + 1:02d}_{slug}.mp4")
        try:
            vid_id, tt_pub_id, _ = produce_one_episode(slug, item["topic"], publish_at, final_mp4)
        except Exception as ep_err:
            print(f"[cloud] Episode '{slug}' BLOCKED/SKIPPED: {ep_err}", flush=True)
            continue

        state["processed_slugs"].append(slug)
        state["uploaded_history"].append({
            "slug": slug,
            "youtube_id": vid_id,
            "publish_at": publish_at,
            "tiktok_publish_id": tt_pub_id,
        })
        state["last_run_utc"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if slug not in topics["done"]:
            topics["done"].append(slug)
        save_json(STATE_PATH, state)
        save_json(TOPICS_PATH, topics)


if __name__ == "__main__":
    main()
