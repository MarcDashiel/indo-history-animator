"""
Multi-Agent Indonesian History Animator Pipeline (v2)
1. VoiceoverAgent      -> Generates Indonesian TTS narration (gTTS) FIRST & syncs exact scene durations!
2. BlenderDioramaAgent -> Renders each 2.5D diorama scene with distinct camera shots & animations
3. AssemblerAgent      -> Encodes PNG sequences + voiceover MP3 + burned-in Indonesian subtitles via FFmpeg
"""

import json
import os
import shutil
import subprocess
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT_DIR, "config.json")
RENDER_SCRIPT = os.path.join(ROOT_DIR, "blender_setup", "render_diorama.py")


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_ffmpeg_exe():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def format_srt_time(seconds):
    ms = int(round((seconds - int(seconds)) * 1000))
    total_sec = int(seconds)
    h = total_sec // 3600
    m = (total_sec % 3600) // 60
    s = total_sec % 60
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


class VoiceoverAgent:
    def generate_and_sync(self, storyboard, audio_dir):
        """Generates Indonesian gTTS MP3 per scene and syncs exact scene duration_sec."""
        from gtts import gTTS
        from mutagen.mp3 import MP3

        os.makedirs(audio_dir, exist_ok=True)
        audio_files = []
        for idx, scene in enumerate(storyboard.get("scenes", [])):
            text = scene.get("narration", "").strip()
            out_mp3 = os.path.join(audio_dir, f"scene_{idx:02d}.mp3")
            if text:
                print(f"[VoiceoverAgent] Generating Indonesian voiceover for scene {idx:02d}...")
                tts = gTTS(text=text, lang="id", tld="co.id", slow=False)
                tts.save(out_mp3)
                dur = MP3(out_mp3).info.length
                scene["duration_sec"] = round(dur + 0.35, 2)
                print(f"  -> {out_mp3} ({dur:.2f}s)")
                audio_files.append(out_mp3)
            else:
                scene["duration_sec"] = scene.get("duration_sec", 4.0)
                audio_files.append(None)
        return audio_files


class BlenderDioramaAgent:
    def __init__(self, blender_exe):
        self.blender_exe = blender_exe

    def render_storyboard(self, storyboard_path, output_dir, scene_index=-1, preview=True, still=False):
        cmd = [
            self.blender_exe,
            "--background",
            "--python", RENDER_SCRIPT,
            "--",
            "--storyboard", storyboard_path,
            "--scene", str(scene_index),
            "--output-dir", output_dir,
        ]
        if preview:
            cmd.append("--preview")
        if still:
            cmd.append("--still")

        print(f"[BlenderDioramaAgent] Running Blender ({'still' if still else 'animation'}, preview={preview})...")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(result.stderr)
            raise RuntimeError(f"Blender failed with exit code {result.returncode}")
        print("[BlenderDioramaAgent] Render complete.")
        return output_dir


class AssemblerAgent:
    def __init__(self):
        self.ffmpeg = get_ffmpeg_exe()

    def build_srt(self, storyboard, srt_path):
        t = 0.0
        lines = []
        for idx, scene in enumerate(storyboard.get("scenes", []), start=1):
            dur = float(scene.get("duration_sec", 5.0))
            text = scene.get("narration", "").strip()
            if text:
                lines.append(f"{idx}\n{format_srt_time(t)} --> {format_srt_time(t + dur)}\n{text}\n")
            t += dur
        with open(srt_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        return srt_path

    def assemble(self, storyboard, video_dir, audio_files, final_output, fps=12):
        scenes = storyboard.get("scenes", [])
        merged_clips = []
        temp_dir = os.path.join(video_dir, "_temp")
        os.makedirs(temp_dir, exist_ok=True)

        for idx, scene in enumerate(scenes):
            frames_pattern = os.path.join(video_dir, f"scene_{idx:02d}_frames", "frame_%04d.png")
            aud = audio_files[idx] if idx < len(audio_files) else None
            out_clip = os.path.join(temp_dir, f"muxed_{idx:02d}.mp4")

            if aud and os.path.exists(aud):
                cmd = [
                    self.ffmpeg, "-y",
                    "-framerate", str(fps),
                    "-i", frames_pattern,
                    "-i", aud,
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k",
                    "-shortest",
                    out_clip,
                ]
            else:
                cmd = [
                    self.ffmpeg, "-y",
                    "-framerate", str(fps),
                    "-i", frames_pattern,
                    "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest",
                    out_clip,
                ]
            subprocess.run(cmd, check=True, capture_output=True)
            merged_clips.append(out_clip)

        concat_list = os.path.join(temp_dir, "concat.txt")
        with open(concat_list, "w", encoding="utf-8") as f:
            for clip in merged_clips:
                safe_path = clip.replace("\\", "/")
                f.write(f"file '{safe_path}'\n")

        concat_mp4 = os.path.join(temp_dir, "concat.mp4")
        subprocess.run(
            [self.ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", concat_mp4],
            check=True,
            capture_output=True,
        )

        srt_path = os.path.join(temp_dir, "captions.srt")
        self.build_srt(storyboard, srt_path)

        srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:")
        style = "FontName=Arial,FontSize=13,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Alignment=2,MarginV=40"
        cmd_final = [
            self.ffmpeg, "-y",
            "-i", concat_mp4,
            "-vf", f"subtitles='{srt_escaped}':force_style='{style}'",
            "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "copy",
            final_output,
        ]
        subprocess.run(cmd_final, check=True, capture_output=True)
        print(f"[AssemblerAgent] Final TikTok video saved to: {final_output}")
        return final_output


def main():
    cfg = load_config()
    preview_mode = "--full" not in sys.argv
    storyboard_path = os.path.join(ROOT_DIR, "tan_malaka_deep.json")
    for i, arg in enumerate(sys.argv):
        if arg == "--storyboard" and i + 1 < len(sys.argv):
            storyboard_path = sys.argv[i + 1]

    with open(storyboard_path, "r", encoding="utf-8") as f:
        storyboard = json.load(f)

    out_dir = os.path.join(ROOT_DIR, "output_v2")
    audio_dir = os.path.join(out_dir, "audio")
    os.makedirs(out_dir, exist_ok=True)

    # Step 1: Generate Indonesian Voiceover FIRST & sync exact durations
    vo_agent = VoiceoverAgent()
    audio_files = vo_agent.generate_and_sync(storyboard, audio_dir)

    # Save synced storyboard so Blender renders exact frame counts matching voiceover
    synced_path = os.path.join(out_dir, "synced_storyboard.json")
    with open(synced_path, "w", encoding="utf-8") as f:
        json.dump(storyboard, f, indent=2, ensure_ascii=False)

    # Step 2: Render all scenes in Blender with distinct camera shots
    blender_agent = BlenderDioramaAgent(cfg["blender_executable"])
    blender_agent.render_storyboard(synced_path, out_dir, scene_index=-1, preview=preview_mode, still=False)

    # Step 3: Assemble final MP4 with audio + subtitles
    assembler = AssemblerAgent()
    final_mp4 = os.path.join(out_dir, "tan_malaka_final.mp4")
    fps = 12 if preview_mode else 30
    assembler.assemble(storyboard, out_dir, audio_files, final_mp4, fps=fps)


if __name__ == "__main__":
    main()
