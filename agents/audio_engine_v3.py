"""
Audio Engine v3:
1. Energetic Indonesian Male Neural Narrator (`id-ID-ArdiNeural`, +18% rate, -4Hz authoritative pitch)
   with automatic word/phrase-boundary capture (`edge-tts`) + retry resilience!
2. Broadcast vocal punch (FFmpeg compressor + presence EQ)
3. Procedural Dark Investigative Documentary BGM (pulsing sub-bass + tense minor pad + investigative clock tick)
4. Cinematic transition SFX (`boom`, `whoosh`, `boom_flash`) mixed cleanly underneath the voiceover!
"""

import asyncio
import json
import math
import os
import subprocess
import wave
import numpy as np
from mutagen.mp3 import MP3

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_ffmpeg_exe():
    import shutil
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


async def synth_beat_edge_tts(text, voice, rate, pitch, out_mp3, retries=4):
    import edge_tts
    last_err = None
    for attempt in range(retries):
        try:
            comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
            word_events = []
            with open(out_mp3, "wb") as audio_f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        audio_f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        word_events.append({
                            "text": chunk["text"],
                            "start": round(chunk["offset"] / 10_000_000, 3),
                            "end": round((chunk["offset"] + chunk["duration"]) / 10_000_000, 3),
                        })
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 500:
                return word_events
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after {retries} attempts: {last_err}")


def build_word_chunks(narration, duration, word_events=None, max_words=4):
    """Splits narration into short 3-4 word punchy TikTok karaoke caption chunks with exact timings."""
    if word_events and len(word_events) >= 2:
        chunks = []
        for i in range(0, len(word_events), max_words):
            grp = word_events[i:i + max_words]
            chunks.append({
                "words": [w["text"] for w in grp],
                "start": grp[0]["start"],
                "end": grp[-1]["end"] + 0.08,
            })
        if chunks:
            chunks[0]["start"] = 0.0
            chunks[-1]["end"] = duration
        return chunks

    # Proportional syllable/character timing fallback
    raw_words = narration.split()
    groups = [raw_words[i:i + max_words] for i in range(0, len(raw_words), max_words)]
    weights = [sum(len(w) + 1 for w in g) for g in groups]
    total_w = max(1, sum(weights))
    speech_dur = max(0.5, duration - 0.15)
    t = 0.0
    chunks = []
    for g, w in zip(groups, weights):
        dt = speech_dur * (w / total_w)
        chunks.append({"words": g, "start": round(t, 3), "end": round(t + dt, 3)})
        t += dt
    if chunks:
        chunks[-1]["end"] = duration
    return chunks


def generate_investigative_bgm_and_sfx(total_duration, beat_starts, sfx_types, out_wav, sr=44100):
    """Synthesizes dark @surutsejenak-style investigative documentary BGM + transition booms/whooshes."""
    n = int((total_duration + 1.0) * sr)
    t = np.linspace(0, total_duration + 1.0, n, endpoint=False)

    # 1. Dark pulsing investigative sub-bass (D minor: D2=73.42Hz, Bb1=58.27Hz, A1=55.0Hz)
    prog = np.where((t % 16) < 8, 73.42, np.where((t % 16) < 12, 58.27, 55.0))
    phase = 2 * np.pi * np.cumsum(prog) / sr
    pulse = 0.55 + 0.45 * np.sin(2 * np.pi * 2.0 * t)  # 120 BPM eighth-note pulse
    bass = 0.16 * np.tanh(1.8 * np.sin(phase)) * pulse

    # 2. Moody minor atmospheric pad (D3, F3, A3)
    pad = (
        0.045 * np.sin(2 * np.pi * 146.83 * t)
        + 0.035 * np.sin(2 * np.pi * 174.61 * t)
        + 0.040 * np.sin(2 * np.pi * 220.00 * t)
    ) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.25 * t))

    # 3. Subtle investigative clock-tick pulse (every 0.5s = 120 BPM)
    tick_env = np.exp(-45.0 * (t % 0.5))
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 1, n)
    tick = 0.035 * noise * tick_env * np.sin(2 * np.pi * 2200 * t)

    mix = bass + pad + tick

    # 4. Cinematic SFX at each beat transition
    for b_start, sfx in zip(beat_starts, sfx_types):
        idx0 = int(b_start * sr)
        if idx0 >= n:
            continue
        if "boom" in sfx:
            dur_s = min(int(0.85 * sr), n - idx0)
            ts = np.linspace(0, dur_s / sr, dur_s, endpoint=False)
            freq_drop = 110.0 * np.exp(-6.5 * ts) + 34.0
            boom = 0.38 * np.sin(2 * np.pi * np.cumsum(freq_drop) / sr) * np.exp(-3.8 * ts)
            impact_click = 0.14 * rng.normal(0, 1, dur_s) * np.exp(-35.0 * ts)
            mix[idx0:idx0 + dur_s] += boom + impact_click
        elif "whoosh" in sfx:
            dur_s = min(int(0.45 * sr), n - idx0)
            ts = np.linspace(0, dur_s / sr, dur_s, endpoint=False)
            env = np.sin(np.pi * ts / (dur_s / sr)) ** 1.5
            whoosh = 0.16 * rng.normal(0, 1, dur_s) * env * np.sin(2 * np.pi * (300 + 900 * ts) * ts)
            mix[idx0:idx0 + dur_s] += whoosh

    # Fade out last 1.2s
    fade_len = min(int(1.2 * sr), n)
    mix[-fade_len:] *= np.linspace(1.0, 0.0, fade_len)
    mix = np.clip(mix, -0.95, 0.95)
    pcm = (mix * 32767).astype(np.int16)

    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


def prepare_all_audio(storyboard_path, out_dir):
    with open(storyboard_path, "r", encoding="utf-8") as f:
        sb = json.load(f)

    audio_dir = os.path.join(out_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)

    voice = sb.get("voice", "id-ID-ArdiNeural")
    rate = sb.get("voice_rate", "+18%")
    pitch = sb.get("voice_pitch", "-4Hz")

    beat_starts = []
    sfx_types = []
    t_cursor = 0.0
    beat_mp3s = []

    for beat in sb["beats"]:
        idx = beat["id"]
        out_mp3 = os.path.join(audio_dir, f"beat_{idx:02d}.mp3")
        print(f"[AudioEngine] Synthesizing Beat {idx:02d} ({voice}, rate={rate})...")
        word_events = asyncio.run(synth_beat_edge_tts(beat["narration"], voice, rate, pitch, out_mp3))
        dur = MP3(out_mp3).info.length
        beat_dur = round(dur + 0.22, 2)
        beat["duration_sec"] = beat_dur
        beat["start_sec"] = round(t_cursor, 3)
        beat["caption_chunks"] = build_word_chunks(beat["narration"], beat_dur, word_events, max_words=4)
        beat_starts.append(t_cursor)
        sfx_types.append(beat.get("sfx", "whoosh"))
        beat_mp3s.append(out_mp3)
        t_cursor += beat_dur
        print(f"  -> {beat_dur:.2f}s ({len(beat['caption_chunks'])} punchy caption chunks)")

    sb["total_duration_sec"] = round(t_cursor, 2)

    # Build background music + transition SFX track
    bgm_wav = os.path.join(audio_dir, "bgm_sfx.wav")
    generate_investigative_bgm_and_sfx(t_cursor, beat_starts, sfx_types, bgm_wav)

    # Concatenate voiceover with exact padded durations & mix with BGM + broadcast vocal punch via FFmpeg
    ffmpeg = get_ffmpeg_exe()
    padded_wavs = []
    for beat, mp3_path in zip(sb["beats"], beat_mp3s):
        pwav = os.path.join(audio_dir, f"padded_{beat['id']:02d}.wav")
        subprocess.run([
            ffmpeg, "-y", "-i", mp3_path,
            "-af", f"apad=whole_dur={beat['duration_sec']}",
            "-ar", "44100", "-ac", "1", pwav
        ], check=True, capture_output=True)
        padded_wavs.append(pwav)

    concat_txt = os.path.join(audio_dir, "vo_concat.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for pw in padded_wavs:
            f.write(f"file '{pw.replace(chr(92), '/')}'\n")

    vo_full = os.path.join(audio_dir, "vo_full.wav")
    subprocess.run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", concat_txt, "-c", "copy", vo_full],
                   check=True, capture_output=True)

    master_aac = os.path.join(audio_dir, "master_audio.m4a")
    # Boost vocal presence + compress voiceover, mix cleanly over dark investigative BGM
    subprocess.run([
        ffmpeg, "-y",
        "-i", vo_full,
        "-i", bgm_wav,
        "-filter_complex",
        "[0:a]highpass=f=85,equalizer=f=3200:t=q:w=1.2:g=3.5,acompressor=threshold=-18dB:ratio=3:attack=5:release=60,volume=1.45[vo];"
        "[1:a]volume=0.38[bgm];"
        "[vo][bgm]amix=inputs=2:duration=first:dropout_transition=0[out]",
        "-map", "[out]",
        "-c:a", "aac", "-b:a", "192k",
        master_aac,
    ], check=True, capture_output=True)

    synced_json = os.path.join(out_dir, "synced_v3.json")
    with open(synced_json, "w", encoding="utf-8") as f:
        json.dump(sb, f, indent=2, ensure_ascii=False)

    print(f"[AudioEngine] Master audio ready: {master_aac} (Total: {t_cursor:.2f}s)")
    return synced_json, master_aac


if __name__ == "__main__":
    sb_path = os.path.join(ROOT_DIR, "storyboard_v3_tan_malaka.json")
    out_d = os.path.join(ROOT_DIR, "output_v3")
    prepare_all_audio(sb_path, out_d)
