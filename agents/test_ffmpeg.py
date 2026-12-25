import os
import subprocess
import imageio_ffmpeg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")
exe = imageio_ffmpeg.get_ffmpeg_exe()

srt = os.path.join(OUT, "test.srt")
with open(srt, "w", encoding="utf-8") as f:
    f.write("1\n00:00:00,000 --> 00:00:04,000\nSelama ratusan tahun, emas Kerajaan Sriwijaya menghilang tanpa jejak...\n")

srt_esc = srt.replace("\\", "/").replace(":", "\\:")
style = "FontName=Arial,FontSize=14,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Alignment=2,MarginV=45"
out_mp4 = os.path.join(OUT, "sample_preview.mp4")

subprocess.run([
    exe, "-y",
    "-loop", "1", "-i", os.path.join(OUT, "scene_00.png"),
    "-t", "4",
    "-vf", f"subtitles='{srt_esc}':force_style='{style}'",
    "-c:v", "libx264", "-pix_fmt", "yuv420p",
    out_mp4,
], check=True)
print("FFMPEG_ASSEMBLE_OK:", out_mp4)
