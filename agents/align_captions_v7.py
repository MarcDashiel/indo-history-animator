"""
Exact Word-Timestamp Aligner for v7 Gemini TTS using `gemini-transcribe-1`.
Fixes caption/dubbing drift by replacing character-weight estimation with real
millisecond-accurate word timestamps extracted directly from `vo_full.wav`.
"""

import base64
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audio_engine_v6 import get_ffmpeg_exe, get_wav_duration  # noqa: E402

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT_DIR, "config.json")
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


def load_key():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        if cfg.get("gemini_api_key"):
            return cfg["gemini_api_key"]
    return os.environ.get("GEMINI_API_KEY", "")


def parse_offset_sec(val):
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        s = val.strip().rstrip("s")
        try:
            return float(s)
        except ValueError:
            pass
    return 0.0


def norm_word(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def transcribe_words(wav_path, api_key, model="gemini-transcribe-1"):
    ff = get_ffmpeg_exe()
    tmp_mp3 = wav_path.replace(".wav", "_align.mp3")
    subprocess.run([ff, "-y", "-i", wav_path, "-ar", "16000", "-ac", "1", "-b:a", "48k", tmp_mp3],
                   check=True, capture_output=True)
    with open(tmp_mp3, "rb") as f:
        audio_b64 = base64.b64encode(f.read()).decode("utf-8")

    body = {
        "model": model,
        "input": [{
            "type": "user_input",
            "content": [{
                "type": "audio",
                "data": audio_b64,
                "mime_type": "audio/mp3",
            }],
        }],
        "generation_config": {
            "transcription_config": {
                "mode": {
                    "type": "verbatim",
                    "timestamp_granularities": ["word"],
                },
                "language_codes": ["id-ID"],
            }
        },
    }
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", "replace")
        raise RuntimeError(f"Transcribe HTTP {e.code}: {err[:500]}")

    words = []
    for step in data.get("steps", []) or []:
        for c in step.get("content", []) or []:
            for ann in c.get("annotations", []) or []:
                if ann.get("type") == "word_info" or ("start_offset" in ann and "text" in ann):
                    words.append({
                        "word": ann.get("text", "").strip(),
                        "start": parse_offset_sec(ann.get("start_offset", ann.get("start_time", 0.0))),
                        "end": parse_offset_sec(ann.get("end_offset", ann.get("end_time", 0.0))),
                    })
    if not words:
        raw_dbg = wav_path.replace(".wav", "_transcribe_debug.json")
        with open(raw_dbg, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        raise RuntimeError(f"No word_info annotations returned; saved raw response to {raw_dbg}")
    return words


def align_storyboard(synced_json, wav_path, out_json):
    key = load_key()
    with open(synced_json, "r", encoding="utf-8") as f:
        sb = json.load(f)

    total_dur = round(get_wav_duration(wav_path), 2)
    print(f"[Align] Extracting exact word timestamps from {wav_path} ({total_dur:.2f}s)...", flush=True)
    tw = transcribe_words(wav_path, key)
    print(f"[Align] Got {len(tw)} transcribed words ({tw[0]['start']:.2f}s -> {tw[-1]['end']:.2f}s)", flush=True)

    # Save raw word list for inspection/reuse
    words_out = out_json.replace(".json", "_words.json")
    with open(words_out, "w", encoding="utf-8") as f:
        json.dump(tw, f, indent=2, ensure_ascii=False)

    # Match each beat's word sequence greedily to the transcribed word timeline
    t_idx = 0
    beat_ranges = []
    for beat in sb["beats"]:
        b_words = [w for w in beat["narration"].split() if w.strip()]
        n_bw = len(b_words)
        # Anchor start of beat to first matching word in lookahead window
        first_norm = norm_word(b_words[0])
        matched_start_idx = t_idx
        for k in range(t_idx, min(len(tw), t_idx + 14)):
            if norm_word(tw[k]["word"]) == first_norm:
                matched_start_idx = k
                break

        # Advance roughly n_bw words, snapping end to last matching word in lookahead
        last_norm = norm_word(b_words[-1])
        est_end = min(len(tw) - 1, matched_start_idx + n_bw - 1)
        matched_end_idx = est_end
        for k in range(max(matched_start_idx, est_end - 4), min(len(tw), est_end + 8)):
            if norm_word(tw[k]["word"]) == last_norm:
                matched_end_idx = k
                break

        beat_ranges.append((matched_start_idx, matched_end_idx, b_words))
        t_idx = min(len(tw) - 1, matched_end_idx + 1)

    # Convert matched word indices to exact beat start/end & 3-4 word caption chunks
    for bi, (beat, (si, ei, _)) in enumerate(zip(sb["beats"], beat_ranges)):
        b_start = 0.0 if bi == 0 else tw[si]["start"]
        if bi < len(beat_ranges) - 1:
            next_si = beat_ranges[bi + 1][0]
            b_end = tw[next_si]["start"]
        else:
            b_end = total_dur
        b_dur = round(max(0.5, b_end - b_start), 3)

        # Build 3-4 word caption chunks directly from the REAL transcribed words
        slice_words = tw[si:ei + 1]
        chunks = []
        max_words = 4
        for ci in range(0, len(slice_words), max_words):
            grp = slice_words[ci:ci + max_words]
            c_start = max(0.0, grp[0]["start"] - b_start)
            c_end = max(c_start + 0.15, grp[-1]["end"] - b_start + 0.06)
            chunks.append({
                "words": [w["word"] for w in grp],
                "start": round(c_start, 3),
                "end": round(min(b_dur, c_end), 3),
            })
        if chunks:
            chunks[-1]["end"] = round(b_dur, 3)

        beat["start_sec"] = round(b_start, 3)
        beat["duration_sec"] = round(b_dur, 2)
        beat["caption_chunks"] = chunks
        print(f"  Beat {beat['id']:02d}: {b_start:6.2f}s -> {b_end:6.2f}s ({b_dur:5.2f}s, {len(chunks)} synced chunks)", flush=True)

    sb["total_duration_sec"] = total_dur
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(sb, f, indent=2, ensure_ascii=False)
    print(f"[Align] Saved exact synced storyboard -> {out_json}", flush=True)


if __name__ == "__main__":
    out_dir = os.path.join(ROOT_DIR, "output_v7")
    align_storyboard(
        os.path.join(out_dir, "synced_v7.json"),
        os.path.join(out_dir, "audio", "vo_full.wav"),
        os.path.join(out_dir, "synced_v7_exact.json"),
    )
