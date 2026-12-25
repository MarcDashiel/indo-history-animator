import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "agents"))
from pipeline import load_config, BlenderDioramaAgent, AssemblerAgent

cfg = load_config()
out_dir = os.path.join(ROOT, "output_v2")
synced_path = os.path.join(out_dir, "synced_storyboard.json")
with open(synced_path, "r", encoding="utf-8") as f:
    storyboard = json.load(f)

audio_files = [os.path.join(out_dir, "audio", f"scene_{i:02d}.mp3") for i in range(len(storyboard["scenes"]))]

blender_agent = BlenderDioramaAgent(cfg["blender_executable"])
blender_agent.render_storyboard(synced_path, out_dir, scene_index=-1, preview=True, still=False)

assembler = AssemblerAgent()
final_mp4 = os.path.join(out_dir, "tan_malaka_final.mp4")
assembler.assemble(storyboard, out_dir, audio_files, final_mp4, fps=12)
