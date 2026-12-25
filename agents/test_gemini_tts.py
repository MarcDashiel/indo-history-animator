import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audio_engine_v7 as v7

cfg = v7.load_cfg()
out = os.path.join(os.path.dirname(HERE), "output_v7", "tests")
os.makedirs(out, exist_ok=True)
text = "Fakta unik sejarah Indonesia yang nggak pernah diajarin di buku sekolah! Pahlawan Nasional Tan Malaka ternyata punya dua makam!"
for voice in ("Puck", "Fenrir"):
    p = os.path.join(out, f"test_{voice}.wav")
    v7.tts_clause(text, "excited", cfg["gemini_api_key"], voice, p)
    print("OK", p, os.path.getsize(p))
