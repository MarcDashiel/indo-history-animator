"""
Audio Engine v6 (100% Native Indonesian Accent + Upbeat "Fun Fact / Sejarah Seru" Vibe):
1. 100% Native Indonesian Neural Voice (zero English accent!) with brisk, lively TikTok Fun-Fact pacing (+18% to +25%),
   dynamic pitch/energy inflection per clause (`excited`, `punch`, `fast_story`, `serious`), and tight 0.08s cuts!
2. Playful, Curious "Kok Bisa / Sejarah Seru" Edutainment Backsound (F-Major 124 BPM wooden marimba arpeggio +
   bouncy pizzicato bass + light shaker/woodblock groove — zero horror/creepy drone!)
3. Bright Fun-Fact SFX (`pop_ding` chime + `whoosh_pop` swipe) + gentle FFmpeg sidechain auto-ducking.
"""

import asyncio
import json
import os
import subprocess
import wave
import numpy as np

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Lively Fun-Fact emotion profiles for 100% native Indonesian voice (no slow/creepy pitch-down!)
EMOTION_PROFILES = {
    "excited": (
        "+19%",
        "asetrate=24000*1.02,aresample=44100,atempo=1.00,equalizer=f=3300:t=q:w=1.1:g=2.8,volume=1.18",
    ),
    "punch": (
        "+17%",
        "asetrate=24000*1.01,aresample=44100,atempo=1.00,equalizer=f=2900:t=q:w=1.1:g=2.8,volume=1.18",
    ),
    "fast_story": (
        "+18%",
        "aresample=44100,equalizer=f=3100:t=q:w=1.2:g=1.8,volume=1.06",
    ),
    "serious": (
        "+14%",
        "asetrate=24000*0.985,aresample=44100,atempo=1.01,equalizer=f=2500:t=q:w=1.1:g=1.8,volume=1.06",
    ),
}


def get_ffmpeg_exe():
    import shutil
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


async def synth_clause_edge_tts(text, voice, rate, out_mp3, retries=6):
    import edge_tts
    last_err = None
    for attempt in range(retries):
        try:
            comm = edge_tts.Communicate(text=text.strip(), voice=voice, rate=rate)
            with open(out_mp3, "wb") as audio_f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        audio_f.write(chunk["data"])
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 400:
                return
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after {retries} attempts: {last_err}")


def get_wav_duration(wav_path):
    with wave.open(wav_path, "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def build_chunks_for_clause(text, start_offset, speech_dur, max_words=4):
    raw_words = text.strip().split()
    groups = [raw_words[i:i + max_words] for i in range(0, len(raw_words), max_words)]
    weights = [sum(len(w) + 1 for w in g) for g in groups]
    total_w = max(1, sum(weights))
    t = start_offset
    chunks = []
    for g, w in zip(groups, weights):
        dt = speech_dur * (w / total_w)
        chunks.append({"words": g, "start": round(t, 3), "end": round(t + dt, 3)})
        t += dt
    return chunks


def synth_marimba_note(freq, dur_sec, sr=44100, velocity=1.0):
    """Bright, playful wooden marimba mallet pluck (F-major fun-fact vibe!)."""
    n = int(dur_sec * sr)
    t = np.linspace(0, dur_sec, n, endpoint=False)
    attack = 1.0 - np.exp(-t / 0.003)
    # Marimba characteristic: fundamental + strong 4th harmonic wooden mallet transient
    tone = (
        1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-5.8 * t)
        + 0.45 * np.sin(2 * np.pi * (freq * 4.0) * t) * np.exp(-22.0 * t)
        + 0.18 * np.sin(2 * np.pi * (freq * 2.0) * t) * np.exp(-9.0 * t)
    )
    return velocity * attack * tone


def synth_pizzicato_bass(freq, dur_sec, sr=44100, velocity=1.0):
    """Bouncy staccato upright pizzicato bass pluck."""
    n = int(dur_sec * sr)
    t = np.linspace(0, dur_sec, n, endpoint=False)
    attack = 1.0 - np.exp(-t / 0.005)
    tone = (
        0.90 * np.sin(2 * np.pi * freq * t) * np.exp(-7.5 * t)
        + 0.55 * np.sin(2 * np.pi * (freq * 2.0) * t) * np.exp(-10.0 * t)
        + 0.25 * np.sin(2 * np.pi * (freq * 3.0) * t) * np.exp(-14.0 * t)
    )
    return velocity * attack * tone


def generate_funfact_bgm_and_sfx(total_duration, beat_starts, sfx_types, out_wav, sr=44100):
    """
    Composes an upbeat, curious, smart "Fun Fact / Kok Bisa / Sejarah Seru" soundtrack:
    - F Major -> C Major -> D Minor -> Bb Major @ 125 BPM (0.24s eighth-note bounce)
    - Wooden marimba syncopated riff + bouncy pizzicato bass + crisp shaker & woodblock groove
    - Bright pop-ding & whoosh-pop fun-fact transitions (ZERO creepy horror sounds!)
    """
    dur_total = total_duration + 1.2
    n = int(dur_total * sr)
    mix = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(123)

    # Bright, curious F-Major edutainment progression (each bar = 8 eighth-notes * 0.24s = 1.92s)
    chords = [
        # F Major: F4, A4, C5, F5, C5, A4, G4, A4
        {"bass": 87.31, "arp": [349.23, 440.00, 523.25, 698.46, 523.25, 440.00, 392.00, 440.00]},
        # C Major: E4, G4, C5, E5, D5, C5, G4, E4
        {"bass": 65.41, "arp": [329.63, 392.00, 523.25, 659.25, 587.33, 523.25, 392.00, 329.63]},
        # D Minor (playful relative minor): D4, F4, A4, D5, C5, A4, F4, A4
        {"bass": 73.42, "arp": [293.66, 349.23, 440.00, 587.33, 523.25, 440.00, 349.23, 440.00]},
        # Bb Major (uplifting): D4, F4, Bb4, D5, C5, Bb4, F4, G4
        {"bass": 58.27, "arp": [293.66, 349.23, 466.16, 587.33, 523.25, 466.16, 349.23, 392.00]},
    ]

    eighth = 0.24  # 125 BPM upbeat bounce!
    bar_sec = eighth * 8
    t_bar = 0.0
    bar_idx = 0

    while t_bar < dur_total - 0.1:
        ch = chords[bar_idx % len(chords)]

        # 1. Syncopated bouncy pizzicato bass on eighth-steps 0, 3, 6
        for b_step, b_vel in ((0, 0.24), (3, 0.18), (6, 0.20)):
            bt0 = t_bar + b_step * eighth
            if bt0 >= dur_total - 0.05:
                break
            b_wave = synth_pizzicato_bass(ch["bass"] * 2.0, min(0.45, dur_total - bt0), sr=sr, velocity=b_vel)
            bi0 = int(bt0 * sr)
            mix[bi0:bi0 + len(b_wave)] += b_wave

        # 2. Playful wooden marimba melody + light shaker/woodblock rhythm
        for step_i, freq in enumerate(ch["arp"]):
            nt0 = t_bar + step_i * eighth
            if nt0 >= dur_total - 0.05:
                break
            ni0 = int(nt0 * sr)

            # Syncopated accent pattern for lively bounce
            vel = 0.22 if step_i in (0, 3, 6) else 0.13
            m_wave = synth_marimba_note(freq, min(0.42, dur_total - nt0), sr=sr, velocity=vel)
            mix[ni0:ni0 + len(m_wave)] += m_wave

            # Light crisp shaker on every eighth note
            sh_len = min(int(0.06 * sr), n - ni0)
            st = np.linspace(0, sh_len / sr, sh_len, endpoint=False)
            sh_amp = 0.035 if step_i % 2 == 0 else 0.022
            shaker = sh_amp * rng.normal(0, 1, sh_len) * np.exp(-55.0 * st) * np.sin(2 * np.pi * 6200 * st)
            mix[ni0:ni0 + sh_len] += shaker

            # Crisp wooden rim-click / woodblock on backbeats (steps 2 & 6)
            if step_i in (2, 6):
                wb_len = min(int(0.08 * sr), n - ni0)
                wt = np.linspace(0, wb_len / sr, wb_len, endpoint=False)
                woodblock = 0.09 * np.sin(2 * np.pi * 920 * wt) * np.exp(-52.0 * wt)
                mix[ni0:ni0 + wb_len] += woodblock

        t_bar += bar_sec
        bar_idx += 1

    # Short bright room reflection (clean & crisp, NOT cavernous horror reverb!)
    room = np.copy(mix)
    for delay_ms, gain in ((55, 0.20), (115, 0.10)):
        d = int((delay_ms / 1000.0) * sr)
        if d < n:
            room[d:] += gain * mix[:-d]
    mix = 0.88 * room

    # 3. Fun-Fact Pop-Ding & Whoosh-Pop Transition SFX
    for b_start, sfx in zip(beat_starts, sfx_types):
        idx0 = int(b_start * sr)
        if idx0 >= n:
            continue
        if "ding" in sfx:
            # Cute pitch-up bubble pop + bright major chime (F6 + C7)
            dur_s = min(int(0.45 * sr), n - idx0)
            ts = np.linspace(0, dur_s / sr, dur_s, endpoint=False)
            pop_f = 280 + 520 * np.clip(ts / 0.06, 0, 1)
            pop = 0.16 * np.sin(2 * np.pi * np.cumsum(pop_f) / sr) * np.exp(-28.0 * ts)
            chime = (
                0.13 * np.sin(2 * np.pi * 1396.91 * ts) * np.exp(-7.5 * ts)
                + 0.08 * np.sin(2 * np.pi * 2093.00 * ts) * np.exp(-10.0 * ts)
            )
            mix[idx0:idx0 + dur_s] += pop + chime
        else:
            # Crisp upbeat swipe + pop
            dur_s = min(int(0.28 * sr), n - idx0)
            ts = np.linspace(0, dur_s / sr, dur_s, endpoint=False)
            env = np.sin(np.pi * ts / (dur_s / sr)) ** 1.4
            swipe = 0.09 * rng.normal(0, 1, dur_s) * env * np.sin(2 * np.pi * (450 + 1100 * ts) * ts)
            mix[idx0:idx0 + dur_s] += swipe

    peak = max(1e-6, np.max(np.abs(mix)))
    mix = (mix / peak) * 0.72
    fade_len = min(int(1.2 * sr), n)
    mix[-fade_len:] *= np.linspace(1.0, 0.0, fade_len)
    pcm = (np.clip(mix, -0.98, 0.98) * 32767).astype(np.int16)

    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


def prepare_all_audio(storyboard_path, out_dir, voice_override=None):
    with open(storyboard_path, "r", encoding="utf-8") as f:
        sb = json.load(f)

    audio_dir = os.path.join(out_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)
    ffmpeg = get_ffmpeg_exe()
    voice = voice_override or sb.get("voice", "id-ID-GadisNeural")

    beat_starts = []
    sfx_types = []
    t_cursor = 0.0
    beat_wavs = []

    for beat in sb["beats"]:
        idx = beat["id"]
        segments = beat.get("segments", [])
        clause_wavs = []
        beat_chunks = []
        local_t = 0.0

        print(f"[AudioEngine v6] Synthesizing Beat {idx:02d} ({voice})...", flush=True)
        for si, seg in enumerate(segments):
            txt = seg["text"].strip()
            emo = seg.get("emotion", "fast_story")
            pause_after = float(seg.get("pause_after", 0.09))
            rate, af = EMOTION_PROFILES.get(emo, EMOTION_PROFILES["fast_story"])

            raw_clip = os.path.join(audio_dir, f"b{idx:02d}_s{si:02d}_raw.mp3")
            proc_speech = os.path.join(audio_dir, f"b{idx:02d}_s{si:02d}_speech.wav")
            padded_clause = os.path.join(audio_dir, f"b{idx:02d}_s{si:02d}_pad.wav")

            asyncio.run(synth_clause_edge_tts(txt, voice, rate, raw_clip))
            # Trim trailing TTS silence cleanly so pacing is ultra-snappy!
            trim_af = "silenceremove=start_periods=1:start_silence=0.02:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.03:start_threshold=-45dB,areverse," + af
            subprocess.run([ffmpeg, "-y", "-i", raw_clip, "-af", trim_af, "-ar", "44100", "-ac", "1", proc_speech],
                           check=True, capture_output=True)

            speech_dur = get_wav_duration(proc_speech)
            clause_total = round(speech_dur + pause_after, 3)
            subprocess.run([
                ffmpeg, "-y", "-i", proc_speech,
                "-af", f"apad=whole_dur={clause_total}",
                "-ar", "44100", "-ac", "1", padded_clause
            ], check=True, capture_output=True)

            c_chunks = build_chunks_for_clause(txt, local_t, speech_dur + pause_after, max_words=4)
            beat_chunks.extend(c_chunks)
            clause_wavs.append(padded_clause)
            local_t = round(local_t + clause_total, 3)

        b_list = os.path.join(audio_dir, f"b{idx:02d}_concat.txt")
        with open(b_list, "w", encoding="utf-8") as f:
            for cw in clause_wavs:
                f.write(f"file '{cw.replace(chr(92), '/')}'\n")
        beat_wav = os.path.join(audio_dir, f"beat_{idx:02d}.wav")
        subprocess.run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", b_list, "-c", "copy", beat_wav],
                       check=True, capture_output=True)

        beat_dur = round(get_wav_duration(beat_wav), 2)
        if beat_chunks:
            beat_chunks[-1]["end"] = beat_dur
        beat["duration_sec"] = beat_dur
        beat["start_sec"] = round(t_cursor, 3)
        beat["caption_chunks"] = beat_chunks
        beat["narration"] = " ".join(s["text"].strip() for s in segments)

        beat_starts.append(t_cursor)
        sfx_types.append(beat.get("sfx", "whoosh_pop"))
        beat_wavs.append(beat_wav)
        t_cursor += beat_dur
        print(f"  -> {beat_dur:.2f}s", flush=True)

    sb["total_duration_sec"] = round(t_cursor, 2)

    bgm_wav = os.path.join(audio_dir, "bgm_funfact_v6.wav")
    generate_funfact_bgm_and_sfx(t_cursor, beat_starts, sfx_types, bgm_wav)

    concat_txt = os.path.join(audio_dir, "vo_concat.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for bw in beat_wavs:
            f.write(f"file '{bw.replace(chr(92), '/')}'\n")

    vo_full = os.path.join(audio_dir, "vo_full.wav")
    subprocess.run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", concat_txt, "-c", "copy", vo_full],
                   check=True, capture_output=True)

    master_aac = os.path.join(audio_dir, "master_audio.m4a")
    subprocess.run([
        ffmpeg, "-y",
        "-i", vo_full,
        "-i", bgm_wav,
        "-filter_complex",
        "[0:a]highpass=f=90,equalizer=f=3500:t=q:w=1.1:g=2.8,"
        "acompressor=threshold=-17dB:ratio=2.6:attack=6:release=85,volume=1.55,asplit=2[vo][voside];"
        "[1:a]highpass=f=95,lowpass=f=6500,volume=0.16[bgmraw];"
        "[bgmraw][voside]sidechaincompress=threshold=0.025:ratio=4.2:attack=10:release=300[bgmduck];"
        "[vo][bgmduck]amix=inputs=2:duration=first:dropout_transition=0,alimiter=limit=0.95[out]",
        "-map", "[out]",
        "-c:a", "aac", "-b:a", "192k",
        master_aac,
    ], check=True, capture_output=True)

    synced_json = os.path.join(out_dir, "synced_v6.json")
    with open(synced_json, "w", encoding="utf-8") as f:
        json.dump(sb, f, indent=2, ensure_ascii=False)

    print(f"[AudioEngine v6] Master audio ready: {master_aac} (Total: {t_cursor:.2f}s)", flush=True)
    return synced_json, master_aac


if __name__ == "__main__":
    import sys
    voice_arg = sys.argv[1] if len(sys.argv) > 1 else "id-ID-GadisNeural"
    sb_path = os.path.join(ROOT_DIR, "storyboard_v6_funfact.json")
    out_d = os.path.join(ROOT_DIR, "output_v6")
    prepare_all_audio(sb_path, out_d, voice_override=voice_arg)
