"""
VoiceStudio (debpalash/VoiceStudio) client via its ElevenLabs-compatible local API.
Not yet tested against a running instance (VoiceStudio is not installed here yet).

Usage:  python agents/voicestudio_client.py --check
        python agents/voicestudio_client.py --say "Halo, ini tes suara." --out test.wav
Config (config.json): voicestudio_url (default http://127.0.0.1:3900/elevenlabs), voicestudio_api_key, voicestudio_voice_id
"""

import argparse
import base64
import json
import os
import sys
import urllib.request

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cfg():
    with open(os.path.join(ROOT_DIR, "config.json"), "r", encoding="utf-8") as f:
        c = json.load(f)
    return (
        c.get("voicestudio_url", "http://127.0.0.1:3900/elevenlabs").rstrip("/"),
        c.get("voicestudio_api_key") or os.environ.get("OMNIVOICE_API_KEY", ""),
        c.get("voicestudio_voice_id", "default"),
    )


def _req(url, key, body=None, timeout=900):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["xi-api-key"] = key
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def check():
    base, key, _ = cfg()
    voices = json.loads(_req(f"{base}/v1/voices", key, timeout=10))
    print("OK. Voices:", [v.get("name") for v in voices.get("voices", [])][:10])


def synth(text, out_wav, voice_id=None):
    """Returns per-character alignment (for captions) and writes a 24 kHz wav."""
    base, key, default_voice = cfg()
    vid = voice_id or default_voice
    raw = _req(f"{base}/v1/text-to-speech/{vid}/with-timestamps?output_format=wav_24000", key,
               {"text": text, "model_id": "eleven_multilingual_v2", "language_code": "id"})
    data = json.loads(raw)
    with open(out_wav, "wb") as f:
        f.write(base64.b64decode(data["audio_base64"]))
    return data.get("alignment")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--say")
    ap.add_argument("--out", default="vs_test.wav")
    a = ap.parse_args()
    if a.check:
        check()
    elif a.say:
        synth(a.say, a.out)
        print("wrote", a.out)
    else:
        ap.print_help()
        sys.exit(1)
