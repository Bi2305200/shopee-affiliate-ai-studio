from __future__ import annotations

import asyncio
import math
import re
import struct
import subprocess
import textwrap
import wave
from pathlib import Path
from typing import Any, Callable

import edge_tts
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .ai_engine import generate_scene_image
from .paths import ensure_dirs, find_ffmpeg, find_vietnamese_font

W, H = 1080, 1920
FPS = 30
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _run_ffmpeg(cmd: list[str], cwd: Path | None = None) -> None:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=CREATE_NO_WINDOW,
    )
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.splitlines()[-12:])
        raise RuntimeError(f"FFmpeg lỗi (code {proc.returncode}):\n{tail}")


def _probe_duration(ffmpeg_exe: str, audio_path: Path) -> float:
    """Measure audio duration in seconds using ffmpeg stderr output."""
    proc = subprocess.run(
        [ffmpeg_exe, "-i", str(audio_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=CREATE_NO_WINDOW,
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", proc.stderr)
    if m:
        hh, mm, ss = int(m.group(1)), int(m.group(2)), float(m.group(3))
        return max(1.5, hh * 3600 + mm * 60 + ss)
    return 4.5


def ensure_default_bgm(bgm_dir: Path, style: str = "upbeat") -> Path:
    """Synthesize a clean, royalty-free loopable WAV background track."""
    bgm_dir.mkdir(parents=True, exist_ok=True)
    fname = "bgm_chill.wav" if style == "chill" else "bgm_upbeat.wav"
    out = bgm_dir / fname
    if out.exists() and out.stat().st_size > 50_000:
        return out

    sr = 22050
    dur = 16.0
    total = int(sr * dur)
    chords = (
        [(261.63, 329.63, 392.00), (220.00, 261.63, 329.63), (174.61, 220.00, 261.63), (196.00, 246.94, 293.66)]
        if style == "chill"
        else [(261.63, 329.63, 392.00), (196.00, 246.94, 392.00), (220.00, 261.63, 329.63), (174.61, 220.00, 349.23)]
    )
    bpm = 96.0 if style == "chill" else 118.0
    beat_sec = 60.0 / bpm

    frames = bytearray()
    for i in range(total):
        t = i / sr
        bar_idx = int((t / (dur / 4.0))) % 4
        c = chords[bar_idx]
        # Soft chord pad
        pad = sum(math.sin(2.0 * math.pi * f * t) for f in c) / 3.0
        # Gentle rhythmic pulse per beat
        beat_pos = (t % beat_sec) / beat_sec
        env = math.exp(-beat_pos * (3.2 if style == "chill" else 4.8))
        bass = math.sin(2.0 * math.pi * (c[0] * 0.5) * t) * (0.45 * env)
        plucked = math.sin(2.0 * math.pi * (c[2] * 2.0) * t) * (0.14 * math.exp(-beat_pos * 9.0))
        # Fade edges slightly for seamless loop
        edge = min(1.0, t / 0.08, (dur - t) / 0.08)
        sample = (pad * 0.24 + bass + plucked) * 0.55 * edge
        val = max(-32767, min(32767, int(sample * 32767)))
        frames.extend(struct.pack("<h", val))

    with wave.open(str(out), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))
    return out


async def _edge_tts_async(
    text: str,
    voice: str,
    rate: str,
    out_mp3: Path,
    boundary: str = "SentenceBoundary",
) -> list[dict[str, Any]]:
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, boundary=boundary)
    words: list[dict[str, Any]] = []
    audio_bytes = bytearray()
    async for chunk in comm.stream():
        ctype = chunk.get("type")
        if ctype == "audio":
            audio_bytes.extend(chunk["data"])
        elif ctype in ("WordBoundary", "SentenceBoundary"):
            start_s = chunk["offset"] / 10_000_000.0
            dur_s = chunk["duration"] / 10_000_000.0
            words.append({"type": ctype, "text": chunk["text"], "start": start_s, "end": start_s + dur_s})
    if not audio_bytes:
        raise RuntimeError("Edge-TTS không trả về dữ liệu âm thanh.")
    out_mp3.write_bytes(bytes(audio_bytes))
    return words


def synthesize_scene_audio(
    text: str,
    voice: str,
    rate: str,
    out_mp3: Path,
    ffmpeg_exe: str,
) -> tuple[float, list[dict[str, Any]]]:
    """Generate Vietnamese voiceover via Edge-TTS and return (duration_sec, word_timings)."""
    clean_text = re.sub(r"\s+", " ", (text or "").strip())
    if not clean_text:
        clean_text = "Xem ngay sản phẩm này ở phần bình luận nhé."

    raw_events: list[dict[str, Any]] = []
    last_err: Exception | None = None
    attempts = [
        ("SentenceBoundary", rate),
        ("SentenceBoundary", "+0%"),
        ("WordBoundary", "+0%"),
    ]
    for b_mode, r_val in attempts:
        try:
            raw_events = asyncio.run(_edge_tts_async(clean_text, voice, r_val, out_mp3, boundary=b_mode))
            last_err = None
            break
        except Exception as exc:
            last_err = exc
    if last_err is not None:
        raise RuntimeError(f"Lỗi tạo giọng đọc AI: {last_err}") from last_err

    duration = _probe_duration(ffmpeg_exe, out_mp3)

    # Use WordBoundary directly if available, else distribute smoothly across SentenceBoundary / duration
    word_events = [e for e in raw_events if e.get("type") == "WordBoundary"]
    if word_events:
        return duration, word_events

    sent_events = [e for e in raw_events if e.get("type") == "SentenceBoundary"]
    words: list[dict[str, Any]] = []
    if sent_events:
        for se in sent_events:
            toks = se["text"].split()
            if not toks:
                continue
            weights = [max(2, len(re.sub(r"[^\w]", "", t))) for t in toks]
            total_w = sum(weights)
            span = max(0.3, se["end"] - se["start"])
            cur = se["start"]
            for tok, w in zip(toks, weights):
                dt = span * (w / total_w)
                words.append({"text": tok, "start": cur, "end": cur + dt})
                cur += dt
    if not words:
        toks = clean_text.split()
        weights = [max(2, len(re.sub(r"[^\w]", "", t))) for t in toks]
        total_w = max(1, sum(weights))
        span = max(0.8, duration - 0.2)
        cur = 0.08
        for tok, w in zip(toks, weights):
            dt = span * (w / total_w)
            words.append({"text": tok, "start": cur, "end": cur + dt})
            cur += dt
    return duration, words


def _ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    hh = int(sec // 3600)
    mm = int((sec % 3600) // 60)
    ss = sec % 60
    return f"{hh}:{mm:02d}:{ss:05.2f}"


def _esc_ass(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def build_ass_subtitles(words: list[dict[str, Any]], out_ass: Path, font_name: str = "Segoe UI") -> Path:
    """Create karaoke-highlighted ASS subtitles safely positioned above TikTok/Reels bottom UI."""
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},66,&H00FFFFFF,&H0000D4FF,&H00121212,&H90000000,-1,0,0,0,100,100,0,0,1,6,2,2,72,72,340,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    # Group into punchy 4-word chunks for effortless mobile reading
    chunk_size = 4
    chunks = [words[i : i + chunk_size] for i in range(0, len(words), chunk_size)]
    lines = [header]

    for chunk in chunks:
        if not chunk:
            continue
        for active_idx, active_w in enumerate(chunk):
            st = active_w["start"]
            en = (
                chunk[active_idx + 1]["start"]
                if active_idx + 1 < len(chunk)
                else max(active_w["end"], st + 0.25)
            )
            if en <= st:
                en = st + 0.2
            parts = []
            for j, w in enumerate(chunk):
                txt = _esc_ass(w["text"])
                if j == active_idx:
                    # Bright Shopee yellow/gold highlight on spoken word
                    parts.append(r"{\c&H0024D8FF&\fscx108\fscy108}" + txt + r"{\c&H00FFFFFF&\fscx100\fscy100}")
                else:
                    parts.append(txt)
            line_text = " ".join(parts)
            lines.append(f"Dialogue: 0,{_ass_time(st)},{_ass_time(en)},Default,,0,0,0,,{line_text}\n")

    out_ass.write_text("".join(lines), encoding="utf-8")
    return out_ass


def _fit_cover(im: Image.Image, target_w: int, target_h: int) -> Image.Image:
    return ImageOps.fit(im.convert("RGB"), (target_w, target_h), method=Image.Resampling.LANCZOS)


def _draw_gradient_scrims(base: Image.Image) -> Image.Image:
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # Top scrim for badge + headline readability
    for y in range(470):
        alpha = int(200 * (1.0 - y / 470.0) ** 1.4)
        d.line([(0, y), (W, y)], fill=(10, 12, 20, alpha))
    # Bottom scrim for subtitle legibility
    for y in range(620):
        alpha = int(215 * (y / 620.0) ** 1.35)
        d.line([(0, H - 620 + y), (W, H - 620 + y)], fill=(10, 12, 20, alpha))
    return Image.alpha_composite(base.convert("RGBA"), ov)


def _load_product_photo(product: dict[str, Any], uploads_dir: Path) -> Image.Image | None:
    local_img = (product.get("local_image") or "").strip()
    if local_img:
        p = uploads_dir / local_img
        if p.exists():
            try:
                return Image.open(p).convert("RGB")
            except Exception:
                pass
        p2 = Path(local_img)
        if p2.exists():
            try:
                return Image.open(p2).convert("RGB")
            except Exception:
                pass
    return None


def compose_scene_frame(
    bg_image_path: Path,
    scene: dict[str, Any],
    product: dict[str, Any],
    settings: dict[str, Any],
    uploads_dir: Path,
    out_png: Path,
) -> Path:
    """Compose final 1080x1920 frame with top badges, hook banner, and optional Shopee product showcase card."""
    bg = _fit_cover(Image.open(bg_image_path), W, H)
    use_card = bool(scene.get("use_product_card", False))

    if use_card:
        bg = bg.filter(ImageFilter.GaussianBlur(radius=14))

    canvas = _draw_gradient_scrims(bg)
    draw = ImageDraw.Draw(canvas)

    font_bold = find_vietnamese_font(bold=True)
    font_reg = find_vietnamese_font(bold=False)
    f_badge = ImageFont.truetype(font_bold, 32) if font_bold else ImageFont.load_default()
    f_tag = ImageFont.truetype(font_bold, 30) if font_bold else ImageFont.load_default()
    f_head = ImageFont.truetype(font_bold, 54) if font_bold else ImageFont.load_default()
    f_prod_title = ImageFont.truetype(font_bold, 42) if font_bold else ImageFont.load_default()
    f_price = ImageFont.truetype(font_bold, 58) if font_bold else ImageFont.load_default()
    f_orig = ImageFont.truetype(font_reg, 34) if font_reg else ImageFont.load_default()
    f_cta = ImageFont.truetype(font_bold, 34) if font_bold else ImageFont.load_default()

    code = str(product.get("code") or "01").lstrip("#")
    handle = (settings.get("channel_handle") or "@gocsandeal.vn").strip()

    # 1. Top left Shopee-Orange Product Code Pill (safe below phone status bar)
    pill_text = f"MÃ #{code} · LINK Ở BIO"
    bbox = draw.textbbox((0, 0), pill_text, font=f_badge)
    pw = (bbox[2] - bbox[0]) + 56
    ph = 64
    draw.rounded_rectangle([(56, 118), (56 + pw, 118 + ph)], radius=32, fill=(238, 77, 45, 245))
    draw.text((56 + pw // 2, 118 + ph // 2), pill_text, font=f_badge, fill=(255, 255, 255, 255), anchor="mm")

    # Top right subtle channel handle
    hb = draw.textbbox((0, 0), handle, font=f_tag)
    hw = (hb[2] - hb[0]) + 40
    draw.rounded_rectangle([(W - 56 - hw, 122), (W - 56, 178)], radius=28, fill=(18, 20, 30, 185))
    draw.text((W - 56 - hw // 2, 150), handle, font=f_tag, fill=(235, 240, 255, 235), anchor="mm")

    # 2. Top Hook Headline Card
    headline = (scene.get("headline") or "").strip()
    if headline:
        lines = textwrap.wrap(headline, width=25)[:2]
        line_h = 66
        box_h = 38 + len(lines) * line_h
        draw.rounded_rectangle(
            [(56, 210), (W - 56, 210 + box_h)],
            radius=28,
            fill=(15, 18, 28, 178),
            outline=(255, 198, 76, 140),
            width=3,
        )
        yc = 210 + 20 + line_h // 2
        for ln in lines:
            draw.text((W // 2, yc), ln, font=f_head, fill=(255, 255, 255, 255), anchor="mm")
            yc += line_h

    # 3. Shopee Product Showcase Card for solution / CTA scenes
    if use_card:
        card_top, card_bot = 430, 1345
        card_left, card_right = 88, W - 88
        draw.rounded_rectangle(
            [(card_left, card_top), (card_right, card_bot)],
            radius=44,
            fill=(255, 255, 255, 246),
            outline=(238, 77, 45, 255),
            width=6,
        )

        # Product photo area inside card
        photo_box = (card_left + 44, card_top + 44, card_right - 44, card_top + 520)
        pw_box = photo_box[2] - photo_box[0]
        ph_box = photo_box[3] - photo_box[1]
        prod_im = _load_product_photo(product, uploads_dir)
        if prod_im is not None:
            fitted = _fit_cover(prod_im, pw_box, ph_box)
            # Rounded mask
            mask = Image.new("L", (pw_box, ph_box), 0)
            ImageDraw.Draw(mask).rounded_rectangle([(0, 0), (pw_box, ph_box)], radius=30, fill=255)
            canvas.paste(fitted, (photo_box[0], photo_box[1]), mask)
        else:
            # Sleek illustrated Shopee Mall placeholder box if user hasn't uploaded photo yet
            draw.rounded_rectangle(photo_box, radius=30, fill=(255, 241, 236, 255), outline=(238, 77, 45, 90), width=3)
            draw.text(
                ((photo_box[0] + photo_box[2]) // 2, (photo_box[1] + photo_box[3]) // 2 - 36),
                f"SHOPEE DEAL #{code}",
                font=f_head,
                fill=(238, 77, 45, 255),
                anchor="mm",
            )
            draw.text(
                ((photo_box[0] + photo_box[2]) // 2, (photo_box[1] + photo_box[3]) // 2 + 36),
                product.get("category") or "Sản phẩm chính hãng",
                font=f_cta,
                fill=(110, 80, 75, 255),
                anchor="mm",
            )

        # Badge on photo top-left
        badge_txt = (product.get("badge") or "DEAL HOT").upper()
        bb = draw.textbbox((0, 0), badge_txt, font=f_tag)
        bw = (bb[2] - bb[0]) + 42
        draw.rounded_rectangle(
            [(photo_box[0] + 20, photo_box[1] + 20), (photo_box[0] + 20 + bw, photo_box[1] + 74)],
            radius=16,
            fill=(238, 77, 45, 245),
        )
        draw.text(
            (photo_box[0] + 20 + bw // 2, photo_box[1] + 47),
            badge_txt,
            font=f_tag,
            fill=(255, 255, 255, 255),
            anchor="mm",
        )

        # Product Title (2 lines max)
        pname = product.get("name") or "Sản phẩm Shopee"
        plines = textwrap.wrap(pname, width=30)[:2]
        py = photo_box[3] + 54
        for pl in plines:
            draw.text((W // 2, py), pl, font=f_prod_title, fill=(24, 26, 36, 255), anchor="mm")
            py += 54

        # Price + Original Price row
        price_txt = product.get("price") or "Xem giá ưu đãi"
        orig_txt = product.get("original_price") or ""
        price_y = photo_box[3] + 190
        draw.text((W // 2 - (95 if orig_txt else 0), price_y), price_txt, font=f_price, fill=(238, 77, 45, 255), anchor="mm")
        if orig_txt:
            ox = W // 2 + 165
            draw.text((ox, price_y + 6), orig_txt, font=f_orig, fill=(145, 150, 165, 255), anchor="mm")
            ob = draw.textbbox((ox, price_y + 6), orig_txt, font=f_orig, anchor="mm")
            draw.line([(ob[0] - 4, price_y + 6), (ob[2] + 4, price_y + 6)], fill=(145, 150, 165, 255), width=3)

        # CTA Pill Button inside card
        cta_y = card_bot - 92
        draw.rounded_rectangle(
            [(card_left + 58, cta_y - 42), (card_right - 58, cta_y + 42)],
            radius=42,
            fill=(238, 77, 45, 255),
        )
        cta_label = f"TÌM MÃ #{code} Ở BIO HOẶC BÌNH LUẬN ↓"
        draw.text((W // 2, cta_y), cta_label, font=f_cta, fill=(255, 255, 255, 255), anchor="mm")

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_png, "PNG")
    return out_png


def render_affiliate_video(
    product: dict[str, Any],
    script: dict[str, Any],
    options: dict[str, Any],
    settings: dict[str, Any],
    progress_cb: Callable[[int, str], None] | None = None,
) -> dict[str, Any]:
    """Full end-to-end 9:16 vertical affiliate MP4 render pipeline."""
    def report(pct: int, msg: str) -> None:
        if progress_cb:
            progress_cb(pct, msg)

    dirs = ensure_dirs()
    ffmpeg_exe = find_ffmpeg(settings.get("ffmpeg_path", ""))
    if not ffmpeg_exe:
        raise RuntimeError(
            "Không tìm thấy FFmpeg trên máy. Hãy cài đặt bằng lệnh 'winget install Gyan.FFmpeg' "
            "hoặc chỉ định đường dẫn ffmpeg.exe trong tab Cài đặt."
        )

    voice = options.get("voice") or settings.get("default_voice") or "vi-VN-HoaiMyNeural"
    speed = options.get("speed") or settings.get("default_speed") or "+12%"
    image_mode = options.get("image_mode") or "auto"
    bgm_style = options.get("bgm_style") or "upbeat"
    scenes = script.get("scenes") or []
    if not scenes:
        raise RuntimeError("Kịch bản không có cảnh nào để render.")

    code = str(product.get("code") or "01").lstrip("#")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", product.get("id", "prod")).strip("_")
    import time

    job_tag = f"aff_{code}_{slug}_{int(time.time())}"
    work_dir = dirs["work"] / job_tag
    work_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = dirs["videos"] / f"{job_tag}.mp4"

    report(8, "Đang chuẩn bị nhạc nền không bản quyền...")
    bgm_wav = ensure_default_bgm(dirs["bgm"], style=bgm_style) if bgm_style != "none" else None

    scene_clips: list[Path] = []
    image_sources: list[str] = []
    total_duration = 0.0
    n_scenes = len(scenes)

    for idx, sc in enumerate(scenes, start=1):
        base_pct = 10 + int((idx - 1) / n_scenes * 72)
        report(base_pct, f"Cảnh {idx}/{n_scenes}: Đang tạo ảnh AI & giọng đọc tiếng Việt...")

        raw_img = work_dir / f"raw_{idx}.png"
        _, src_label = generate_scene_image(
            prompt=sc.get("image_prompt") or "cozy modern room aesthetic",
            out_path=raw_img,
            headline=sc.get("headline") or "",
            tag=sc.get("tag") or f"CẢNH {idx}",
            scene_index=idx,
            image_mode=image_mode,
            settings=settings,
        )
        image_sources.append(src_label)

        frame_png = work_dir / f"frame_{idx}.png"
        compose_scene_frame(
            bg_image_path=raw_img,
            scene=sc,
            product=product,
            settings=settings,
            uploads_dir=dirs["uploads"],
            out_png=frame_png,
        )

        audio_mp3 = work_dir / f"voice_{idx}.mp3"
        dur, words = synthesize_scene_audio(
            text=sc.get("narration") or "",
            voice=voice,
            rate=speed,
            out_mp3=audio_mp3,
            ffmpeg_exe=ffmpeg_exe,
        )
        # Small breathing pad at end of each scene
        scene_dur = dur + 0.35
        total_duration += scene_dur

        ass_file = work_dir / f"sub_{idx}.ass"
        build_ass_subtitles(words, ass_file, font_name="Segoe UI")

        report(base_pct + int(36 / n_scenes), f"Cảnh {idx}/{n_scenes}: Đang dựng hiệu ứng chuyển động & phụ đề...")
        clip_mp4 = work_dir / f"clip_{idx}.mp4"
        frames_cnt = max(30, int(round(scene_dur * FPS)))

        # Alternate subtle zoom-in and slow zoom-out for dynamic TikTok feel
        if idx % 2 == 1:
            z_expr = f"1+0.07*on/{frames_cnt}"
        else:
            z_expr = f"1.07-0.07*on/{frames_cnt}"

        vf = (
            f"scale=1240:2204:force_original_aspect_ratio=increase,crop=1240:2204,"
            f"zoompan=z='{z_expr}':d={frames_cnt}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},"
            f"ass=sub_{idx}.ass,format=yuv420p"
        )
        cmd = [
            ffmpeg_exe,
            "-y",
            "-loop", "1",
            "-i", frame_png.name,
            "-i", audio_mp3.name,
            "-vf", vf,
            "-af", f"apad=whole_dur={scene_dur:.3f}",
            "-t", f"{scene_dur:.3f}",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "22",
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "44100",
            "-ac", "2",
            "-r", str(FPS),
            clip_mp4.name,
        ]
        _run_ffmpeg(cmd, cwd=work_dir)
        scene_clips.append(clip_mp4)

    report(86, "Đang ghép các cảnh và hòa âm nhạc nền...")
    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text(
        "\n".join(f"file '{c.name}'" for c in scene_clips),
        encoding="utf-8",
    )
    merged_mp4 = work_dir / "merged.mp4"
    _run_ffmpeg(
        [
            ffmpeg_exe,
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_txt.name,
            "-c", "copy",
            merged_mp4.name,
        ],
        cwd=work_dir,
    )

    if bgm_wav and bgm_wav.exists():
        _run_ffmpeg(
            [
                ffmpeg_exe,
                "-y",
                "-i", str(merged_mp4),
                "-stream_loop", "-1",
                "-i", str(bgm_wav),
                "-filter_complex",
                "[1:a]volume=0.14[bg];[0:a][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "0:v:0",
                "-map", "[aout]",
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            cwd=work_dir,
        )
    else:
        _run_ffmpeg(
            [
                ffmpeg_exe,
                "-y",
                "-i", str(merged_mp4),
                "-c", "copy",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            cwd=work_dir,
        )

    # Save thumbnail from scene 1 or CTA card
    thumb_src = work_dir / f"frame_{n_scenes}.png"
    thumb_dst = dirs["videos"] / f"{job_tag}.jpg"
    if thumb_src.exists():
        Image.open(thumb_src).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS).save(
            thumb_dst, "JPEG", quality=86
        )

    report(100, "Hoàn tất render video 9:16!")
    return {
        "filename": out_mp4.name,
        "thumb_filename": thumb_dst.name if thumb_dst.exists() else "",
        "filepath": str(out_mp4),
        "duration": round(total_duration, 1),
        "product_id": product.get("id", ""),
        "product_code": code,
        "product_name": product.get("name", ""),
        "hook_title": script.get("hook_title", ""),
        "voice": voice,
        "image_sources": list(dict.fromkeys(image_sources)),
    }
