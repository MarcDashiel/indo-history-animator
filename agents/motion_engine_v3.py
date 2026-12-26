"""
2.5D Documentary Motion-Graphics Engine v3 (@surutsejenak / ref2 Edition)
Renders full 1080x1920 @ 30fps directly to FFmpeg H.264 pipe + master_audio.m4a:
- Chroma-keyed illustrated paper-cutout characters with drop shadows & silhouette mode
- Multi-plane 2.5D parallax camera (zoom, pan, push-in, damped impact shake)
- Atmospheric spotlight dust particles & dark vignette
- Kinetic Bebas Neue headlines with RGB chromatic aberration slam & expanding red underline
- Viral 3-4 word pop-in TikTok captions with thick black stroke & gold keyword highlights
"""

import json
import math
import os
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAIN_DIR = r"C:\Users\Dashiel\.gemini\antigravity\brain\2f2b8932-c601-48dd-96e7-5c9b0faaa304"

W, H = 1080, 1920
FPS = 30

ASSET_PATHS = {
    "stages": {
        "dual_graves": os.path.join(ROOT_DIR, "assets", "stages", "dual_graves.jpg"),
        "gunung_wilis": os.path.join(ROOT_DIR, "assets", "stages", "gunung_wilis.jpg"),
        "archive_hall": os.path.join(ROOT_DIR, "assets", "stages", "archive_hall.jpg"),
        "colonial_study": os.path.join(ROOT_DIR, "assets", "stages", "colonial_study.jpg"),
        "maritime_nusantara": os.path.join(ROOT_DIR, "assets", "stages", "maritime_nusantara.jpg"),
    },
    "actors": {
        "tan_malaka": os.path.join(ROOT_DIR, "assets", "actors", "tan_malaka.jpg"),
        "officer": os.path.join(ROOT_DIR, "assets", "actors", "officer.jpg"),
        "historian": os.path.join(ROOT_DIR, "assets", "actors", "historian.jpg"),
        "sukarno": os.path.join(ROOT_DIR, "assets", "actors", "sukarno.jpg"),
        "kartini": os.path.join(ROOT_DIR, "assets", "actors", "kartini.jpg"),
        "scholar": os.path.join(ROOT_DIR, "assets", "actors", "scholar.jpg"),
    },
}


def get_ffmpeg_exe():
    import shutil
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def load_font(candidates, size):
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


FONT_BEBAS_PATH = os.path.join(ROOT_DIR, "assets", "fonts", "BebasNeue-Regular.ttf")
WIN_FONTS = r"C:\Windows\Fonts"
LINUX_DEJAVU_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def get_fonts():
    return {
        "header": load_font([os.path.join(WIN_FONTS, "segoeuib.ttf"), os.path.join(WIN_FONTS, "arialbd.ttf"), LINUX_DEJAVU_BOLD], 24),
        "sub": load_font([os.path.join(WIN_FONTS, "segoeuib.ttf"), os.path.join(WIN_FONTS, "bahnschrift.ttf"), os.path.join(WIN_FONTS, "arialbd.ttf"), LINUX_DEJAVU_BOLD], 34),
        "caption": load_font([os.path.join(WIN_FONTS, "seguibl.ttf"), os.path.join(WIN_FONTS, "ariblk.ttf"), os.path.join(WIN_FONTS, "arialbd.ttf"), LINUX_DEJAVU_BOLD], 58),
    }


def get_headline_font(text, max_width=940, base_size=148):
    size = base_size
    while size > 64:
        f = load_font([FONT_BEBAS_PATH, os.path.join(WIN_FONTS, "impact.ttf"), os.path.join(WIN_FONTS, "ariblk.ttf"), LINUX_DEJAVU_BOLD], size)
        bbox = f.getbbox(text)
        w = bbox[2] - bbox[0]
        if w <= max_width:
            return f
        size -= 6
    return load_font([FONT_BEBAS_PATH, os.path.join(WIN_FONTS, "impact.ttf"), LINUX_DEJAVU_BOLD], 64)


def load_stage(path):
    img = Image.open(path).convert("RGB")
    # Cover-fit to 1080x1920 with extra 18% margin for camera pan/zoom
    target_w, target_h = int(W * 1.22), int(H * 1.22)
    src_ratio = img.width / img.height
    dst_ratio = target_w / target_h
    if src_ratio > dst_ratio:
        new_h = target_h
        new_w = int(new_h * src_ratio)
    else:
        new_w = target_w
        new_h = int(new_w / src_ratio)
    img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return img.crop((left, top, left + target_w, top + target_h))


def load_cutout_rgba(path):
    """Chroma-keys #00FF00 green screen cleanly, removes green spill, adds drop shadow, and prepares silhouette variant."""
    img = Image.open(path).convert("RGBA")
    arr = np.array(img, dtype=np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    # Green dominance metric
    max_rb = np.maximum(r, b)
    green_excess = g - max_rb

    # Smooth alpha ramp around boundary so white sticker border has zero jagged pixels
    alpha = np.clip(1.0 - (green_excess - 28.0) / 48.0, 0.0, 1.0)
    # Also ensure pure bright green corners are 0
    is_pure_green = (g > 180) & (r < 110) & (b < 110)
    alpha[is_pure_green] = 0.0

    # Despill green fringe along edge pixels -> push toward clean white border
    spill_mask = (alpha > 0.01) & (green_excess > 10.0)
    arr[:, :, 1][spill_mask] = max_rb[spill_mask]
    arr[:, :, 3] = alpha * 255.0

    clean = Image.fromarray(arr.astype(np.uint8), "RGBA")
    # Crop transparent margins tightly
    bbox = clean.getbbox()
    if bbox:
        clean = clean.crop(bbox)

    # Pre-build dark @surutsejenak paper-cutout silhouette variant (tan/cream matte paper figure)
    sil_arr = np.array(clean, dtype=np.uint8)
    # Keep alpha, fill interior with warm dark parchment silhouette (#7A6A55) + dark inner shading
    lum = 0.299 * sil_arr[:, :, 0] + 0.587 * sil_arr[:, :, 1] + 0.114 * sil_arr[:, :, 2]
    is_white_border = lum > 232
    sil_arr[:, :, 0] = np.where(is_white_border, 195, 34)
    sil_arr[:, :, 1] = np.where(is_white_border, 172, 30)
    sil_arr[:, :, 2] = np.where(is_white_border, 138, 28)
    silhouette = Image.fromarray(sil_arr, "RGBA")

    # Pre-bake soft drop shadow directly onto both normal & silhouette cutouts for 2.5x faster HD rendering!
    def bake_shadow(im):
        pad = 26
        canvas_im = Image.new("RGBA", (im.width + pad, im.height + pad), (0, 0, 0, 0))
        sh_alpha = (np.array(im)[:, :, 3].astype(np.float32) * 0.55).astype(np.uint8)
        sh_arr = np.zeros((*sh_alpha.shape, 4), dtype=np.uint8)
        sh_arr[:, :, 3] = sh_alpha
        canvas_im.alpha_composite(Image.fromarray(sh_arr, "RGBA"), (18, 20))
        canvas_im.alpha_composite(im, (0, 0))
        return canvas_im

    return {"normal": bake_shadow(clean), "silhouette": bake_shadow(silhouette)}


def ease_out_cubic(x):
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_out_back(x):
    x = max(0.0, min(1.0, x))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((x - 1.0) ** 3) + c1 * ((x - 1.0) ** 2)


def compute_camera(mode, p, frame_idx):
    """Returns (zoom, pan_x, pan_y, shake_x, shake_y) where zoom >= 1.0 and pan in [-1, 1]."""
    sx, sy = 0.0, 0.0
    if mode == "zoom_in_center":
        return 1.00 + 0.11 * p, 0.0, -0.15 * p, 0, 0
    if mode == "pan_left_closeup":
        return 1.10 + 0.05 * p, 0.55 - 1.10 * p, 0.05, 0, 0
    if mode == "push_in_hero":
        return 1.02 + 0.14 * ease_out_cubic(p), 0.0, 0.15 - 0.35 * p, 0, 0
    if mode == "pan_right_tension":
        return 1.08 + 0.05 * p, -0.55 + 1.10 * p, 0.0, 0, 0
    if mode == "zoom_in_fast":
        fast_p = ease_out_cubic(min(1.0, p * 1.4))
        return 1.00 + 0.16 * fast_p, 0.0, 0.10 * fast_p, 0, 0
    if mode == "shake_closeup":
        decay = math.exp(-5.0 * p)
        sx = 22.0 * decay * math.sin(frame_idx * 1.9)
        sy = 16.0 * decay * math.cos(frame_idx * 2.3)
        return 1.12 + 0.06 * p, 0.0, 0.10, sx, sy
    if mode == "pull_back_slow":
        return 1.15 - 0.13 * p, 0.0, 0.0, 0, 0
    return 1.0 + 0.08 * p, 0.0, 0.0, 0, 0


def render_stage_frame(stage_img, zoom, pan_x, pan_y, shake_x, shake_y):
    sw, sh = stage_img.size
    crop_w = W / zoom
    crop_h = H / zoom
    max_dx = max(0.0, (sw - crop_w) / 2.0 - 24.0)
    max_dy = max(0.0, (sh - crop_h) / 2.0 - 24.0)
    cx = sw / 2.0 + pan_x * max_dx + shake_x
    cy = sh / 2.0 + pan_y * max_dy + shake_y
    x0 = max(0.0, min(sw - crop_w, cx - crop_w / 2.0))
    y0 = max(0.0, min(sh - crop_h, cy - crop_h / 2.0))
    cropped = stage_img.crop((int(x0), int(y0), int(x0 + crop_w), int(y0 + crop_h)))
    return cropped.resize((W, H), Image.Resampling.BILINEAR).convert("RGBA")


def draw_kinetic_headline(canvas, beat, top_header, fonts, frame_in_beat, is_last_beat=False):
    draw = ImageDraw.Draw(canvas)

    # 1. Top Fun-Fact Series Header Bar + warm pulsing gold indicator
    pulse_alpha = int(185 + 70 * math.sin(frame_in_beat * 0.28))
    draw.ellipse((68, 84, 84, 100), fill=(255, 190, 36, pulse_alpha))
    draw.text((100, 77), top_header, font=fonts["header"], fill=(230, 234, 242, 240))

    # Hook & Finale Callout Pill Badges
    bid = beat.get("id", -1)
    if bid == 0:
        badge_txt = "FAKTA UNIK  •  NGGAK ADA DI BUKU SEKOLAH!"
        bb = fonts["header"].getbbox(badge_txt)
        bw = bb[2] - bb[0]
        draw.rounded_rectangle(((W - bw) // 2 - 28, 1715, (W + bw) // 2 + 28, 1765), radius=18, fill=(245, 168, 18, 240))
        draw.text(((W - bw) // 2, 1726), badge_txt, font=fonts["header"], fill=(15, 15, 20, 255))
    elif is_last_beat:
        badge_txt = "KEPOIN PROFIL  •  MASIH BANYAK FAKTA UNIK >>"
        bb = fonts["header"].getbbox(badge_txt)
        bw = bb[2] - bb[0]
        draw.rounded_rectangle(((W - bw) // 2 - 28, 1715, (W + bw) // 2 + 28, 1765), radius=18, fill=(255, 196, 36, 245))
        draw.text(((W - bw) // 2, 1726), badge_txt, font=fonts["header"], fill=(15, 15, 20, 255))

    # 2. Subheadline (slides up cleanly over first 8 frames)
    sub = beat.get("subheadline", "").upper()
    sub_p = ease_out_cubic(frame_in_beat / 8.0)
    sub_y = int(225 + (1.0 - sub_p) * 24)
    sub_alpha = int(255 * sub_p)
    if sub:
        sbbox = fonts["sub"].getbbox(sub)
        sw = sbbox[2] - sbbox[0]
        draw.text(((W - sw) // 2, sub_y), sub, font=fonts["sub"], fill=(215, 220, 230, sub_alpha))

    # 3. Main Bebas Neue Headline with @surutsejenak RGB Chromatic Aberration Slam!
    headline = beat.get("headline", "").upper()
    if headline:
        hfont = get_headline_font(headline)
        hbbox = hfont.getbbox(headline)
        hw = hbbox[2] - hbbox[0]
        hy = 278

        color_key = beat.get("headline_color", "white")
        if color_key == "red":
            main_col = (242, 42, 36, 255)
        elif color_key == "gold":
            main_col = (248, 200, 68, 255)
        else:
            main_col = (250, 250, 252, 255)

        # RGB split decay over first 7 frames
        if frame_in_beat < 7:
            split = int((7 - frame_in_beat) * 2.6)
            draw.text(((W - hw) // 2 - split, hy), headline, font=hfont, fill=(255, 30, 30, 170))
            draw.text(((W - hw) // 2 + split, hy), headline, font=hfont, fill=(30, 220, 255, 170))

        # Subtle drop shadow
        draw.text(((W - hw) // 2 + 4, hy + 6), headline, font=hfont, fill=(0, 0, 0, 190))
        draw.text(((W - hw) // 2, hy), headline, font=hfont, fill=main_col)

        # 4. Expanding Accent Underline Bar (Warm Gold for Fun-Fact, Crimson only on red conflict beats)
        bar_p = ease_out_cubic(frame_in_beat / 10.0)
        full_bar_w = min(680, max(260, int(hw * 0.88)))
        cur_bar_w = max(8, int(full_bar_w * bar_p))
        bx0 = (W - cur_bar_w) // 2
        by0 = hy + (hbbox[3] - hbbox[1]) + 26
        bar_col = (232, 42, 36, 255) if color_key == "red" else (255, 192, 38, 255)
        draw.rounded_rectangle((bx0, by0, bx0 + cur_bar_w, by0 + 9), radius=4, fill=bar_col)


def is_highlighted_word(word, highlights):
    clean_w = word.strip(".,!?:;\"'()-").lower()
    if any(ch.isdigit() for ch in clean_w):
        return True
    for h in highlights:
        for token in h.lower().split():
            if clean_w == token.strip(".,!?:;\"'()-"):
                return True
    return False


def draw_viral_caption(canvas, beat, fonts, t_in_beat):
    """Draws punchy 3-4 word TikTok pop-in karaoke captions with gold/red keyword highlights."""
    chunks = beat.get("caption_chunks", [])
    active = None
    for ch in chunks:
        if ch["start"] <= t_in_beat <= ch["end"]:
            active = ch
            break
    if not active and chunks:
        if t_in_beat < chunks[0]["start"]:
            active = chunks[0]
        else:
            return
    if not active:
        return

    words = active["words"]
    if not words:
        return

    # Pop-in animation at start of chunk
    dt = max(0.0, t_in_beat - active["start"])
    pop = ease_out_back(min(1.0, dt / 0.14))

    font = fonts["caption"]
    highlights = beat.get("highlights", [])

    # Wrap into at most 2 compact lines (max ~22 chars per line)
    lines = []
    cur = []
    cur_len = 0
    for w in words:
        if cur and (cur_len + len(w) + 1 > 20):
            lines.append(cur)
            cur = [w]
            cur_len = len(w)
        else:
            cur.append(w)
            cur_len += len(w) + (1 if cur_len else 0)
    if cur:
        lines.append(cur)

    # Render caption onto temporary layer for clean pop-scale transform
    cap_w, cap_h = 1000, 280
    layer = Image.new("RGBA", (cap_w, cap_h), (0, 0, 0, 0))
    ldraw = ImageDraw.Draw(layer)

    line_h = 76
    start_y = (cap_h - len(lines) * line_h) // 2
    space_w = font.getbbox(" ")[2] - font.getbbox(" ")[0]

    # Soft dark backdrop pill behind text for 100% readability
    max_lw = 0
    line_widths = []
    for ln in lines:
        lw = sum((font.getbbox(w.upper())[2] - font.getbbox(w.upper())[0]) for w in ln) + space_w * (len(ln) - 1)
        line_widths.append(lw)
        max_lw = max(max_lw, lw)

    pad_x, pad_y = 34, 18
    pill_x0 = (cap_w - max_lw) // 2 - pad_x
    pill_y0 = start_y - pad_y + 6
    pill_x1 = (cap_w + max_lw) // 2 + pad_x
    pill_y1 = start_y + len(lines) * line_h + pad_y - 4
    ldraw.rounded_rectangle((pill_x0, pill_y0, pill_x1, pill_y1), radius=24, fill=(8, 10, 16, 175))

    accent_is_red = beat.get("headline_color") == "red"
    hl_color = (255, 214, 52, 255) if not accent_is_red else (255, 218, 68, 255)

    for li, (ln, lw) in enumerate(zip(lines, line_widths)):
        cx = (cap_w - lw) // 2
        cy = start_y + li * line_h
        for w in ln:
            disp = w.upper()
            wbbox = font.getbbox(disp)
            ww = wbbox[2] - wbbox[0]
            col = hl_color if is_highlighted_word(w, highlights) else (255, 255, 255, 255)
            # Crisp thick black stroke + drop shadow
            ldraw.text((cx + 3, cy + 5), disp, font=font, fill=(0, 0, 0, 220), stroke_width=6, stroke_fill=(0, 0, 0, 220))
            ldraw.text((cx, cy), disp, font=font, fill=col, stroke_width=5, stroke_fill=(0, 0, 0, 255))
            cx += ww + space_w

    scale = max(0.75, min(1.08, 0.86 + 0.14 * pop))
    if abs(scale - 1.0) > 0.005:
        sw, sh = int(cap_w * scale), int(cap_h * scale)
        layer = layer.resize((sw, sh), Image.Resampling.BILINEAR)
    else:
        sw, sh = cap_w, cap_h

    px = (W - sw) // 2
    py = 1525 - sh // 2
    canvas.alpha_composite(layer, (px, py))


def load_rgba_png_cutout(path):
    """Loads an already-transparent RGBA PNG (e.g. per-episode Wikimedia archival Polaroid card) + drop shadow."""
    clean = Image.open(path).convert("RGBA")
    bbox = clean.getbbox()
    if bbox:
        clean = clean.crop(bbox)
    pad = 26
    canvas_im = Image.new("RGBA", (clean.width + pad, clean.height + pad), (0, 0, 0, 0))
    sh_alpha = (np.array(clean)[:, :, 3].astype(np.float32) * 0.55).astype(np.uint8)
    sh_arr = np.zeros((*sh_alpha.shape, 4), dtype=np.uint8)
    sh_arr[:, :, 3] = sh_alpha
    canvas_im.alpha_composite(Image.fromarray(sh_arr, "RGBA"), (18, 20))
    canvas_im.alpha_composite(clean, (0, 0))
    return {"normal": canvas_im, "silhouette": canvas_im}


def render_full_video(synced_json_path, master_audio_path, output_mp4):
    with open(synced_json_path, "r", encoding="utf-8") as f:
        sb = json.load(f)

    print("[MotionEngine] Preloading 9:16 stages & illustrated/archival paper-cutout actors...", flush=True)
    stages = {k: load_stage(p) for k, p in ASSET_PATHS["stages"].items() if os.path.exists(p)}
    actors = {k: load_cutout_rgba(p) for k, p in ASSET_PATHS["actors"].items() if os.path.exists(p)}
    # Load any per-episode dynamic archival portrait cutouts generated by asset_generator.py
    for ck, cp in (sb.get("custom_actors") or {}).items():
        if cp and os.path.exists(cp):
            actors[ck] = load_rgba_png_cutout(cp) if cp.lower().endswith(".png") else load_cutout_rgba(cp)
            print(f"  -> Loaded episode-specific actor '{ck}' from {os.path.basename(cp)}", flush=True)
    fonts = get_fonts()

    # Pre-generate subtle floating dust particles
    rng = np.random.default_rng(7)
    particles = [
        {"x": rng.uniform(120, W - 120), "y": rng.uniform(420, 1550),
         "vx": rng.uniform(-14, 14), "vy": rng.uniform(-22, -8),
         "r": rng.uniform(2.0, 4.5), "a": int(rng.uniform(45, 115))}
        for _ in range(28)
    ]

    # Top/bottom cinematic gradient vignette overlay (cached once!)
    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    v_arr = np.zeros((H, W, 4), dtype=np.uint8)
    ys = np.linspace(0, 1, H)
    top_dark = np.clip((0.36 - ys) / 0.36, 0.0, 1.0) * 165
    bot_dark = np.clip((ys - 0.72) / 0.28, 0.0, 1.0) * 210
    v_arr[:, :, 3] = np.maximum(top_dark, bot_dark).astype(np.uint8)[:, None]
    vig = Image.fromarray(v_arr, "RGBA")

    ffmpeg = get_ffmpeg_exe()
    os.makedirs(os.path.dirname(os.path.abspath(output_mp4)), exist_ok=True)
    cmd = [
        ffmpeg, "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}",
        "-r", str(FPS),
        "-i", "-",
        "-i", master_audio_path,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "19",
        "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        "-shortest",
        output_mp4,
    ]

    print(f"[MotionEngine] Streaming 1080x1920 @ {FPS}fps frames to FFmpeg -> {output_mp4}")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    global_frame = 0
    for beat in sb["beats"]:
        dur = float(beat["duration_sec"])
        n_frames = max(1, int(round(dur * FPS)))
        stage_img = stages[beat["stage"]]
        cam_mode = beat.get("camera", "zoom_in_center")
        sfx = beat.get("sfx", "")

        for fi in range(n_frames):
            p = fi / max(1, n_frames - 1)
            t_in_beat = fi / FPS
            zoom, pan_x, pan_y, sx, sy = compute_camera(cam_mode, p, fi)

            # 1. Multi-plane Stage Background
            frame = render_stage_frame(stage_img, zoom, pan_x, pan_y, sx, sy)

            # 2. Atmospheric Spotlight Dust Motes
            pdraw = ImageDraw.Draw(frame)
            gt = global_frame / FPS
            for pt in particles:
                px = (pt["x"] + pt["vx"] * gt - pan_x * 35) % W
                py = 400 + ((pt["y"] - 400 + pt["vy"] * gt) % 1150)
                r = pt["r"]
                pdraw.ellipse((px - r, py - r, px + r, py + r), fill=(255, 232, 185, pt["a"]))

            # 3. 2.5D Paper-Cutout Characters (with 1.45x foreground parallax + entrance + breathing bob)
            for ci, ch_spec in enumerate(beat.get("characters", [])):
                if ch_spec.get("actor") not in actors:
                    continue
                actor_dict = actors[ch_spec["actor"]]
                variant = "silhouette" if ch_spec.get("silhouette") else "normal"
                base_cutout = actor_dict[variant]

                sc = float(ch_spec.get("scale", 0.80)) * (1.0 + 0.09 * (zoom - 1.0) * 1.45)
                target_h = int(980 * sc)
                target_w = int(base_cutout.width * (target_h / base_cutout.height))
                cutout_scaled = base_cutout.resize((target_w, target_h), Image.Resampling.BILINEAR)

                # Slight puppet sway rotation
                sway_deg = 1.15 * math.sin(gt * 2.1 + ci * 1.7)
                cutout_rot = cutout_scaled.rotate(sway_deg, resample=Image.Resampling.BICUBIC, expand=True)

                pos_name = ch_spec.get("pos", "center")
                base_x = W // 2 if pos_name == "center" else int(W * 0.27) if pos_name == "left" else int(W * 0.73)
                base_y = 1485  # anchor near knees above bottom caption bar

                # Entrance animation over first 13 frames
                ent = ch_spec.get("enter", "none")
                ep = ease_out_back(min(1.0, fi / 13.0))
                off_x, off_y = 0.0, 0.0
                if ent == "bottom":
                    off_y = (1.0 - ep) * 420
                elif ent == "left":
                    off_x = -(1.0 - ep) * 520
                elif ent == "right":
                    off_x = (1.0 - ep) * 520

                # Foreground 1.45x parallax offset + subtle breathing bob
                bob_y = 7.0 * math.sin(gt * 2.8 + ci)
                fg_dx = -pan_x * 68.0 + sx * 1.3
                fg_dy = -pan_y * 36.0 + sy * 1.3

                draw_x = int(base_x - cutout_rot.width // 2 + off_x + fg_dx)
                draw_y = int(base_y - cutout_rot.height + off_y + bob_y + fg_dy)
                frame.alpha_composite(cutout_rot, (draw_x, draw_y))

            # 4. Cinematic Vignette
            frame.alpha_composite(vig, (0, 0))

            # 5. Kinetic Bebas Neue Headline + Expanding Accent Bar
            is_last = (beat["id"] == sb["beats"][-1]["id"])
            draw_kinetic_headline(frame, beat, sb.get("top_header", "FUN FACT SEJARAH  •  FAKTA UNIK NUSANTARA"), fonts, fi, is_last_beat=is_last)

            # 6. Viral 3-4 Word Pop-In Karaoke Captions
            draw_viral_caption(frame, beat, fonts, t_in_beat)

            # 7. Crisp Warm Pop Transition Polish (no horror blood flash!)
            if fi < 3:
                if "ding" in sfx:
                    flash_a = int((3 - fi) * 26)
                    flash = Image.new("RGBA", (W, H), (255, 225, 140, flash_a))
                else:
                    flash_a = int((3 - fi) * 24)
                    flash = Image.new("RGBA", (W, H), (12, 16, 24, flash_a))
                frame.alpha_composite(flash, (0, 0))

            proc.stdin.write(frame.convert("RGB").tobytes())
            global_frame += 1

        print(f"  -> Rendered Beat {beat['id']:02d} ({n_frames} frames, '{beat['headline']}')")

    proc.stdin.close()
    stderr_out = proc.stderr.read().decode("utf-8", errors="replace")
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg encode failed ({ret}):\n{stderr_out[-1200:]}")
    print(f"[MotionEngine] SUCCESS! Saved full HD 1080x1920 @ 30fps documentary: {output_mp4}")


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--synced", default=os.path.join(ROOT_DIR, "output_v3", "synced_v3.json"))
    p.add_argument("--audio", default=os.path.join(ROOT_DIR, "output_v3", "audio", "master_audio.m4a"))
    p.add_argument("--out", default=os.path.join(ROOT_DIR, "output_v3", "tan_malaka_v3_HD.mp4"))
    args = p.parse_args()
    render_full_video(args.synced, args.audio, args.out)
