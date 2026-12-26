"""
Audio Engine v7 (1-Request-Per-Video Gemini 3.8 TTS — supports 3-10 free videos/day!):
- Sends ALL beats of a video in ONE single API call with per-beat `speech_metadata.style` acting directions
  (uses only 1 request per video instead of 16, easily fitting Free Tier daily limits!).
- Auto-fallback: tries `gemini-3.8-flash-tts` first, falls back to `gemini-3.8-flash-lite-tts` on HTTP 429.
- Mixes with upbeat F-Major marimba/pizzicato fun-fact BGM + gentle FFmpeg sidechain auto-ducking.
"""

import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audio_engine_v6 import (  # noqa: E402
    build_chunks_for_clause,
    generate_funfact_bgm_and_sfx,
    get_ffmpeg_exe,
    get_wav_duration,
)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT_DIR, "config.json")
MODELS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"

STYLES = {
    "excited": "Indonesian TikTok storyteller, native Jakarta accent, excited and curious, quick pace, casual and expressive",
    "punch": "native Indonesian, emphatic and teasing, lands the key word with a punch, casual spoken tone",
    "fast_story": "native Indonesian, chatty and fast like telling a friend a juicy fact, natural rhythm, casual",
    "serious": "native Indonesian, lowered voice, slightly dramatic, still conversational",
}


def load_cfg():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def tts_full_script_one_call(beats, api_key, voice, out_wav):
    """Synthesizes the entire multi-beat video in ONE API request (1 req/video!)."""
    content = []
    for beat in beats:
        segs = beat.get("segments", [])
        beat_text = " ".join(s["text"].strip() for s in segs)
        emo = segs[0].get("emotion", "fast_story") if segs else "fast_story"
        content.append({
            "type": "text",
            "text": beat_text,
            "annotations": [{"type": "speech_metadata", "style": STYLES.get(emo, STYLES["fast_story"])}],
        })

    last_err = None
    for model in MODELS:
        body = {
            "model": model,
            "input": [{"type": "user_input", "content": content}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]},
        }
        try:
            print(f"[v7] Calling {model} (1 request for all {len(beats)} beats, voice={voice})...", flush=True)
            req = urllib.request.Request(
                URL, data=json.dumps(body).encode("utf-8"), method="POST",
                headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for step in data.get("steps", []):
                for c in step.get("content", []) or []:
                    if c.get("type") == "audio" and c.get("data"):
                        raw = base64.b64decode(c["data"])
                        if raw[:4] == b"RIFF":
                            with open(out_wav, "wb") as f:
                                f.write(raw)
                        else:
                            with wave.open(out_wav, "wb") as wf:
                                wf.setnchannels(1)
                                wf.setsampwidth(2)
                                wf.setframerate(24000)
                                wf.writeframes(raw)
                        print(f"[v7] Success with {model}!", flush=True)
                        return model
            last_err = RuntimeError(f"{model}: no audio returned")
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:260]
            print(f"[v7] {model} HTTP {e.code}: {msg}", flush=True)
            last_err = RuntimeError(f"HTTP {e.code}: {msg}")
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2.5)
                continue  # try next model
            if e.code in (400, 401, 403):
                break
        except Exception as e:
            last_err = e
            time.sleep(1.5)
    raise RuntimeError(f"Gemini TTS failed: {last_err}")


def prepare(storyboard_path, out_dir):
    cfg = load_cfg()
    key = cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
    if not key:
        raise SystemExit("Missing Gemini API key: set gemini_api_key in config.json or GEMINI_API_KEY.")
    voice = cfg.get("gemini_voice_name", "Puck")

    with open(storyboard_path, "r", encoding="utf-8") as f:
        sb = json.load(f)
    audio_dir = os.path.join(out_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)
    ff = get_ffmpeg_exe()

    raw_full = os.path.join(audio_dir, "vo_raw_full.wav")
    vo_full = os.path.join(audio_dir, "vo_full.wav")
    used_model = tts_full_script_one_call(sb["beats"], key, voice, raw_full)

    # Resample cleanly to 44.1kHz mono & trim leading/trailing silence
    subprocess.run([
        ff, "-y", "-i", raw_full,
        "-af", "silenceremove=start_periods=1:start_silence=0.02:start_threshold=-45dB,"
               "areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,areverse",
        "-ar", "44100", "-ac", "1", vo_full,
    ], check=True, capture_output=True)

    total_dur = round(get_wav_duration(vo_full), 2)

    # Distribute beat durations & caption chunks proportionally by spoken character weight
    beat_texts = [" ".join(s["text"].strip() for s in b["segments"]) for b in sb["beats"]]
    weights = [max(10, len(t) + 8) for t in beat_texts]
    total_w = sum(weights)

    starts, sfx = [], []
    t_cursor = 0.0
    for idx, (beat, txt, w) in enumerate(zip(sb["beats"], beat_texts, weights)):
        bd = round(total_dur * (w / total_w), 2)
        if idx == len(sb["beats"]) - 1:
            bd = round(max(1.0, total_dur - t_cursor), 2)
        chunks = build_chunks_for_clause(txt, 0.0, bd, max_words=4)
        if chunks:
            chunks[-1]["end"] = bd
        beat.update({
            "duration_sec": bd,
            "start_sec": round(t_cursor, 3),
            "caption_chunks": chunks,
            "narration": txt,
        })
        starts.append(t_cursor)
        sfx.append(beat.get("sfx", "whoosh_pop"))
        t_cursor = round(t_cursor + bd, 3)

    sb["total_duration_sec"] = total_dur
    sb["tts_model_used"] = used_model

    bgm = os.path.join(audio_dir, "bgm_funfact.wav")
    generate_funfact_bgm_and_sfx(total_dur, starts, sfx, bgm)

    master = os.path.join(audio_dir, "master_audio.m4a")
    subprocess.run([
        ff, "-y", "-i", vo_full, "-i", bgm, "-filter_complex",
        "[0:a]highpass=f=80,acompressor=threshold=-18dB:ratio=2.2:attack=8:release=100,volume=1.45,asplit=2[vo][side];"
        "[1:a]highpass=f=95,lowpass=f=6500,volume=0.14[b];"
        "[b][side]sidechaincompress=threshold=0.025:ratio=4.2:attack=10:release=300[bd];"
        "[vo][bd]amix=inputs=2:duration=first:dropout_transition=0,alimiter=limit=0.95[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "192k", master,
    ], check=True, capture_output=True)

    synced = os.path.join(out_dir, "synced_v7.json")
    with open(synced, "w", encoding="utf-8") as f:
        json.dump(sb, f, indent=2, ensure_ascii=False)
    print(f"[v7] Master audio ready: {master} ({total_dur:.1f}s via {used_model})", flush=True)


if __name__ == "__main__":
    prepare(os.path.join(ROOT_DIR, "storyboard_v6_funfact.json"), os.path.join(ROOT_DIR, "output_v7"))
