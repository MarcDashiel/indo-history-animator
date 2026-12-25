# Indo History Animator (2.5D Dark Diorama)

Automated multi-agent + Blender 5.1 + Edge-TTS + FFmpeg pipeline for generating 9:16 Indonesian history TikTok/Shorts videos in a 2.5D dark moody diorama style (`ref2`).

## Dependencies (All 100% Free)
- **Blender 5.1** (`C:\Program Files\Blender Foundation\Blender 5.1\blender.exe`)
- **FFmpeg 9.0.2** (bundled via `imageio-ffmpeg` — no manual PATH setup needed)
- **Edge-TTS** (`edge-tts` — Indonesian narrator `id-ID-ArdiNeural`)

## Quick Start

1. **Auto-pick an untold Indonesian history topic & render a fast still preview:**
   ```powershell
   python agents/pipeline.py --auto --still
   ```
2. **Run full autonomous pipeline (Auto-Research + Blender animation + Indonesian TTS + FFmpeg captions) in preview resolution (540x960):**
   ```powershell
   python agents/pipeline.py --auto
   ```
3. **Run full autonomous pipeline in 1080x1920 HD:**
   ```powershell
   python agents/pipeline.py --auto --full
   ```

## Files
- `config.json` — Blender path, 9:16 settings, and Indonesian history sources.
- `sample_storyboard.json` — Example storyboard (*Misteri Emas Kerajaan Sriwijaya di Sungai Musi*).
- `blender_setup/render_diorama.py` — Headless Blender 5.1 2.5D diorama scene builder & renderer.
- `agents/pipeline.py` — Multi-agent orchestrator (BlenderDioramaAgent, VoiceoverAgent, AssemblerAgent).
