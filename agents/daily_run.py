"""
Daily batch runner: python agents/daily_run.py --count 4 [--dry-run] [--full]
For each pending topic: write script -> voiceover -> render -> output/daily/<date>/NN_slug.mp4
Voice: Gemini 3.8 TTS if a key exists and works, else falls back to Edge-TTS (id-ID-GadisNeural).
"""

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

TOPICS = os.path.join(ROOT, "topics.json")


def has_key():
    with open(os.path.join(ROOT, "config.json"), "r", encoding="utf-8") as f:
        cfg = json.load(f)
    return bool(cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY"))


def make_audio(sb_path, work):
    if has_key():
        try:
            import audio_engine_v7 as v7
            v7.prepare(sb_path, work)
            synced_v7 = os.path.join(work, "synced_v7.json")
            vo_full = os.path.join(work, "audio", "vo_full.wav")
            synced_exact = os.path.join(work, "synced_v7_exact.json")
            try:
                import align_captions_v7
                align_captions_v7.align_storyboard(synced_v7, vo_full, synced_exact)
                return synced_exact, "Gemini TTS + Exact Transcribe Sync"
            except Exception as align_err:
                print(f"[daily] Exact alignment skipped ({align_err}); using proportional sync", flush=True)
                return synced_v7, "Gemini TTS"
        except Exception as e:
            print(f"[daily] Gemini TTS failed ({e}); redoing the WHOLE video with Edge-TTS", flush=True)
    import audio_engine_v6 as v6
    synced, _ = v6.prepare_all_audio(sb_path, work, voice_override="id-ID-GadisNeural")
    return synced, "Edge-TTS (fallback)"


SLOTS_GMT8 = ["12:00", "15:00", "17:00", "19:00", "21:00"]


def auto_refill_topics(t, needed):
    """Automatically researches & appends brand-new untold Indonesian history topics when queue runs low."""
    if not has_key() or needed <= 0:
        return
    import re
    import urllib.request
    with open(os.path.join(ROOT, "config.json"), "r", encoding="utf-8") as f:
        key = json.load(f).get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
    existing = set(t.get("done", [])) | {q["slug"] for q in t.get("queue", [])}
    prompt = (
        f"Berikan {needed + 4} ide topik FUN FACT sejarah Indonesia yang UNIK, JARANG DIKETAHUI, dan bukan materi buku teks standar "
        f"(hindari Proklamasi 1945 / Rengasdengklok umum). Contoh gaya: makam ganda Tan Malaka, 16 peti buku Hatta, Pulau Run ditukar Manhattan.\n"
        f"JANGAN PERNAH mengulang topik/slug berikut: {sorted(existing)}\n"
        f'Keluarkan HANYA JSON array valid tanpa markdown: [{{"slug": "snake_case_unik", "topic": "kalimat topik spesifik"}}]'
    )
    url = "https://generativelanguage.googleapis.com/v1beta/interactions"
    for model in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-helium"):
        try:
            body = {"model": model, "input": prompt}
            req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                         headers={"Content-Type": "application/json", "x-goog-api-key": key})
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = "".join(c.get("text", "") for s in data.get("steps", []) if s.get("type") == "model_output"
                           for c in (s.get("content") or []) if c.get("type") == "text")
            m = re.search(r"\[.*\]", text, re.S)
            if not m:
                continue
            items = json.loads(m.group(0))
            added = 0
            for it in items:
                slug = re.sub(r"[^a-z0-9_]", "_", str(it.get("slug", "")).lower()).strip("_")
                topic = str(it.get("topic", "")).strip()
                if slug and topic and slug not in existing:
                    t["queue"].append({"slug": slug, "topic": topic})
                    existing.add(slug)
                    added += 1
            if added:
                with open(TOPICS, "w", encoding="utf-8") as f:
                    json.dump(t, f, indent=2, ensure_ascii=False)
                print(f"[daily] Auto-researched {added} brand-new unique topics via {model}!", flush=True)
                return
        except Exception as e:
            print(f"[daily] Topic refill {model} skipped ({e})", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=4, help="Number of Shorts to produce (capped at 5/day for YouTube quota)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--upload", action="store_true", help="Auto-upload finished videos to YouTube Shorts & TikTok")
    ap.add_argument("--schedule-next-day", action="store_true", help="Schedule YouTube Shorts across tomorrow's GMT+8 slots via --publish-at")
    ap.add_argument("--full", action="store_true", help="unused: renders are always 1080x1920")
    args = ap.parse_args()
    count = max(1, min(args.count, len(SLOTS_GMT8)))

    with open(TOPICS, "r", encoding="utf-8") as f:
        t = json.load(f)
    pending = [q for q in t["queue"] if q["slug"] not in t["done"]]
    if len(pending) < count and not args.dry_run:
        auto_refill_topics(t, count - len(pending))
        pending = [q for q in t["queue"] if q["slug"] not in t["done"]]
    pending = pending[:count]
    today = datetime.date.today()
    tomorrow = (today + datetime.timedelta(days=1)).isoformat()
    out_day = os.path.join(ROOT, "output", "daily", today.isoformat())
    os.makedirs(out_day, exist_ok=True)
    print(f"[daily] {len(pending)} video(s) planned for {today.isoformat()}; key={'yes' if has_key() else 'NO'}", flush=True)
    if len(pending) < count:
        print("[daily] Topic queue is running low: add more entries to topics.json", flush=True)

    existing_today = len([f for f in os.listdir(out_day) if f.endswith(".mp4")])
    for n, item in enumerate(pending, 1):
        slug = item["slug"]
        slot_idx = (existing_today + n - 1) % len(SLOTS_GMT8)
        slot = SLOTS_GMT8[slot_idx]
        publish_at = f"{tomorrow}T{slot}:00+08:00" if args.schedule_next_day else None
        sched_note = f" -> schedule YouTube at {publish_at}" if publish_at else ""
        print(f"[daily] ({n}/{len(pending)}) {slug}: {item['topic']}{sched_note}", flush=True)
        if args.dry_run:
            continue
        work = os.path.join(ROOT, "output", "work", slug)
        os.makedirs(work, exist_ok=True)
        if item.get("storyboard"):
            sb_path = os.path.join(ROOT, item["storyboard"])
        else:
            sb_path = os.path.join(work, "storyboard.json")
            if not os.path.exists(sb_path):
                import script_writer
                script_writer.write_storyboard(item["topic"], sb_path)
        synced, voice = make_audio(sb_path, work)
        audio = os.path.join(work, "audio", "master_audio.m4a")
        final = os.path.join(out_day, f"{n:02d}_{slug}.mp4")
        subprocess.run([sys.executable, "-u", os.path.join(HERE, "motion_engine_v3.py"),
                        "--synced", synced, "--audio", audio, "--out", final], check=True)
        if args.upload:
            with open(synced, "r", encoding="utf-8") as sf:
                sb_meta = json.load(sf)
            title = sb_meta.get("title", slug)
            up_cmd = [sys.executable, os.path.join(HERE, "upload_youtube_tiktok.py"),
                      "--video", final, "--title", title]
            if publish_at:
                up_cmd.extend(["--publish-at", publish_at])
            subprocess.run(up_cmd, check=False)
        t["done"].append(slug)
        with open(TOPICS, "w", encoding="utf-8") as f:
            json.dump(t, f, indent=2, ensure_ascii=False)
        print(f"[daily] DONE {final} (voice: {voice})", flush=True)


if __name__ == "__main__":
    main()
