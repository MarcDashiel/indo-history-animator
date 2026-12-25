"""
Audio Engine v4:
- Natural Conversational Indonesian Narrator (`en-US-BrianMultilingualNeural` at +8% conversational storytelling pace)
- Warm Moody Documentary Backsound (D-minor felt-piano arpeggio + warm cello/violin string pad + stereo reverb)
  audible on phone & laptop speakers (200Hz-1200Hz mid-range harmonics), mixed gently with FFmpeg auto-ducking
  so it enhances the mood without ever overpowering the voice!
"""

import asyncio
import json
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

    raw_words = narration.split()
    groups = [raw_words[i:i + max_words] for i in range(0, len(raw_words), max_words)]
    weights = [sum(len(w) + 1 for w in g) for g in groups]
    total_w = max(1, sum(weights))
    speech_dur = max(0.5, duration - 0.18)
    t = 0.0
    chunks = []
    for g, w in zip(groups, weights):
        dt = speech_dur * (w / total_w)
        chunks.append({"words": g, "start": round(t, 3), "end": round(t + dt, 3)})
        t += dt
    if chunks:
        chunks[-1]["end"] = duration
    return chunks


def synth_felt_piano_note(freq, dur_sec, sr=44100, velocity=1.0):
    n = int(dur_sec * sr)
    t = np.linspace(0, dur_sec, n, endpoint=False)
    # Soft felt hammer attack (12ms) + warm natural decay
    attack = 1.0 - np.exp(-t / 0.012)
    tone = (
        1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-1.45 * t)
        + 0.42 * np.sin(2 * np.pi * (freq * 2.001) * t) * np.exp(-2.3 * t)
        + 0.16 * np.sin(2 * np.pi * (freq * 3.003) * t) * np.exp(-3.4 * t)
        + 0.06 * np.sin(2 * np.pi * (freq * 4.006) * t) * np.exp(-4.8 * t)
    )
    return velocity * attack * tone


def generate_cinematic_bgm_and_sfx(total_duration, beat_starts, sfx_types, out_wav, sr=44100):
    """
    Composes a moody, atmospheric history-documentary soundtrack:
    - Felt piano minor arpeggio progression: Dm -> Bbmaj7 -> Gm7 -> A7sus4 -> A7 (audible on all speakers!)
    - Warm bowed cello & viola string sustain pad
    - Multi-tap hall reverb for cinematic depth
    - Subtle transition swells & soft low impacts
    """
    dur_total = total_duration + 1.5
    n = int(dur_total * sr)
    mix = np.zeros(n, dtype=np.float64)

    # 4-bar chord progression in D minor (each chord = 3.2 seconds, 8 arpeggio eighth-notes @ 0.40s)
    chords = [
        # Dm: D3, A3, D4, F4, A4, F4, D4, A3
        {"pad": [146.83, 220.00, 293.66, 349.23],
         "arp": [293.66, 440.00, 587.33, 698.46, 880.00, 698.46, 587.33, 440.00]},
        # Bbmaj7: Bb2, F3, A3, D4, F4
        {"pad": [116.54, 174.61, 220.00, 293.66],
         "arp": [233.08, 349.23, 440.00, 587.33, 698.46, 587.33, 440.00, 349.23]},
        # Gm7: G2, D3, Bb3, D4, F4
        {"pad": [98.00, 196.00, 233.08, 293.66],
         "arp": [196.00, 293.66, 466.16, 587.33, 698.46, 587.33, 466.16, 293.66]},
        # A7sus4 -> A7: A2, E3, A3, D4 -> C#4
        {"pad": [110.00, 164.81, 220.00, 277.18],
         "arp": [220.00, 329.63, 440.00, 587.33, 554.37, 440.00, 329.63, 277.18]},
    ]

    step_sec = 0.42  # ~142 BPM eighth-note gentle investigative pulse
    bar_sec = step_sec * 8
    t_bar = 0.0
    bar_idx = 0

    while t_bar < dur_total - 0.2:
        ch = chords[bar_idx % len(chords)]
        # 1. Bowed warm string pad for this bar
        pad_dur = min(bar_sec + 0.6, dur_total - t_bar)
        pn = int(pad_dur * sr)
        pt = np.linspace(0, pad_dur, pn, endpoint=False)
        # Smooth bow swell & release envelope
        env = np.sin(np.pi * np.clip(pt / pad_dur, 0, 1)) ** 0.85
        vibrato = 1.0 + 0.0025 * np.sin(2 * np.pi * 5.1 * pt)
        pad_wave = np.zeros(pn, dtype=np.float64)
        for fi, f0 in enumerate(ch["pad"]):
            amp = 0.11 if fi == 0 else 0.075
            pad_wave += amp * (
                np.sin(2 * np.pi * f0 * vibrato * pt)
                + 0.30 * np.sin(2 * np.pi * (f0 * 2.0) * vibrato * pt)
            )
        i0 = int(t_bar * sr)
        mix[i0:i0 + pn] += pad_wave * env

        # 2. Felt piano arpeggio notes
        for ni, note_f in enumerate(ch["arp"]):
            nt0 = t_bar + ni * step_sec
            if nt0 >= dur_total - 0.1:
                break
            ndur = min(1.65, dur_total - nt0)
            vel = 0.20 if ni in (0, 4) else 0.135
            note_wave = synth_felt_piano_note(note_f, ndur, sr=sr, velocity=vel)
            ni0 = int(nt0 * sr)
            mix[ni0:ni0 + len(note_wave)] += note_wave

        t_bar += bar_sec
        bar_idx += 1

    # 3. Warm multi-tap concert hall reverb on the music bed
    reverb = np.copy(mix)
    for delay_ms, gain in ((85, 0.34), (170, 0.22), (280, 0.14), (410, 0.09)):
        d = int((delay_ms / 1000.0) * sr)
        if d < n:
            reverb[d:] += gain * mix[:-d]
    mix = 0.78 * reverb

    # 4. Subtle, classy transition SFX (never overpowering!)
    rng = np.random.default_rng(99)
    for b_start, sfx in zip(beat_starts, sfx_types):
        idx0 = int(b_start * sr)
        if idx0 >= n:
            continue
        if "boom" in sfx:
            dur_s = min(int(0.75 * sr), n - idx0)
            ts = np.linspace(0, dur_s / sr, dur_s, endpoint=False)
            freq_drop = 95.0 * np.exp(-6.0 * ts) + 38.0
            boom = 0.24 * np.sin(2 * np.pi * np.cumsum(freq_drop) / sr) * np.exp(-4.0 * ts)
            soft_thud = 0.06 * rng.normal(0, 1, dur_s) * np.exp(-32.0 * ts)
            mix[idx0:idx0 + dur_s] += boom + soft_thud
        elif "whoosh" in sfx:
            dur_s = min(int(0.38 * sr), n - idx0)
            ts = np.linspace(0, dur_s / sr, dur_s, endpoint=False)
            env = np.sin(np.pi * ts / (dur_s / sr)) ** 1.6
            whoosh = 0.085 * rng.normal(0, 1, dur_s) * env * np.sin(2 * np.pi * (280 + 650 * ts) * ts)
            mix[idx0:idx0 + dur_s] += whoosh

    # Normalize BGM track cleanly to -3 dBFS peak before FFmpeg gentle ducked mixing
    peak = max(1e-6, np.max(np.abs(mix)))
    mix = (mix / peak) * 0.70

    fade_len = min(int(1.6 * sr), n)
    mix[-fade_len:] *= np.linspace(1.0, 0.0, fade_len)
    pcm = (np.clip(mix, -0.98, 0.98) * 32767).astype(np.int16)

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

    voice = sb.get("voice", "en-US-BrianMultilingualNeural")
    rate = sb.get("voice_rate", "+8%")
    pitch = sb.get("voice_pitch", "+0Hz")

    beat_starts = []
    sfx_types = []
    t_cursor = 0.0
    beat_mp3s = []

    for beat in sb["beats"]:
        idx = beat["id"]
        out_mp3 = os.path.join(audio_dir, f"beat_{idx:02d}.mp3")
        print(f"[AudioEngine v4] Synthesizing Beat {idx:02d} ({voice}, rate={rate})...", flush=True)
        word_events = asyncio.run(synth_beat_edge_tts(beat["narration"], voice, rate, pitch, out_mp3))
        dur = MP3(out_mp3).info.length
        # Natural conversational breathing pause (0.28s) between beats
        beat_dur = round(dur + 0.28, 2)
        beat["duration_sec"] = beat_dur
        beat["start_sec"] = round(t_cursor, 3)
        beat["caption_chunks"] = build_word_chunks(beat["narration"], beat_dur, word_events, max_words=4)
        beat_starts.append(t_cursor)
        sfx_types.append(beat.get("sfx", "soft_whoosh"))
        beat_mp3s.append(out_mp3)
        t_cursor += beat_dur
        print(f"  -> {beat_dur:.2f}s ({len(beat['caption_chunks'])} caption chunks)", flush=True)

    sb["total_duration_sec"] = round(t_cursor, 2)

    bgm_wav = os.path.join(audio_dir, "bgm_cinematic.wav")
    generate_cinematic_bgm_and_sfx(t_cursor, beat_starts, sfx_types, bgm_wav)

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
    # Warm natural podcast voice EQ + auto-ducked subtle cinematic piano/strings BGM (audible, NOT too loud!)
    subprocess.run([
        ffmpeg, "-y",
        "-i", vo_full,
        "-i", bgm_wav,
        "-filter_complex",
        "[0:a]highpass=f=80,equalizer=f=240:t=q:w=1.0:g=1.8,equalizer=f=3400:t=q:w=1.2:g=2.2,"
        "acompressor=threshold=-18dB:ratio=2.5:attack=8:release=90,volume=1.55,asplit=2[vo][voside];"
        "[1:a]highpass=f=90,lowpass=f=4800,volume=0.145[bgmraw];"
        "[bgmraw][voside]sidechaincompress=threshold=0.025:ratio=4.5:attack=12:release=380[bgmduck];"
        "[vo][bgmduck]amix=inputs=2:duration=first:dropout_transition=0,alimiter=limit=0.95[out]",
        "-map", "[out]",
        "-c:a", "aac", "-b:a", "192k",
        master_aac,
    ], check=True, capture_output=True)

    synced_json = os.path.join(out_dir, "synced_v4.json")
    with open(synced_json, "w", encoding="utf-8") as f:
        json.dump(sb, f, indent=2, ensure_ascii=False)

    print(f"[AudioEngine v4] Master audio ready: {master_aac} (Total: {t_cursor:.2f}s)", flush=True)
    return synced_json, master_aac


if __name__ == "__main__":
    sb_path = os.path.join(ROOT_DIR, "storyboard_v4_tan_malaka.json")
    out_d = os.path.join(ROOT_DIR, "output_v4")
    prepare_all_audio(sb_path, out_d)
