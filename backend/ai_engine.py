from __future__ import annotations

import base64
import io
import json
import random
import re
import textwrap
import urllib.parse
from pathlib import Path
from typing import Any

import requests
from PIL import Image, ImageDraw, ImageFont

from .paths import find_vietnamese_font


VISUAL_STYLE_PROMPTS: dict[str, str] = {
    "3d_pixar": (
        "3D Pixar-style stylized illustration, vibrant studio lighting, expressive character, "
        "clean composition, ultra detailed, vertical 9:16 mobile frame, no text, no watermark"
    ),
    "cinematic": (
        "photorealistic cinematic lifestyle photography, warm natural lighting, shallow depth of field, "
        "modern Vietnamese apartment aesthetic, vertical 9:16 framing, no text, no watermark"
    ),
    "anime": (
        "modern Japanese anime key visual, crisp lineart, cozy bright colors, expressive mood, "
        "high detail background, vertical 9:16 composition, no text, no watermark"
    ),
    "minimal": (
        "clean Scandinavian editorial illustration, soft pastel gradients, modern aesthetic, "
        "balanced composition, vertical 9:16 mobile frame, no text, no watermark"
    ),
}


def _extract_json_block(raw: str) -> dict[str, Any] | None:
    raw = (raw or "").strip()
    if not raw:
        return None
    # Strip markdown fences
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, flags=re.S)
    candidate = m.group(1) if m else raw
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(candidate[start : end + 1])
    except Exception:
        return None


def _offline_script(product: dict[str, Any], style: str, visual_style: str) -> dict[str, Any]:
    code = str(product.get("code") or "01").lstrip("#")
    name = product.get("name") or "Sản phẩm tiện ích"
    price = product.get("price") or "giá cực mềm"
    cat = product.get("category") or "đời sống"
    pain = product.get("pain_point") or "nhiều lúc bừa bộn và mất thời gian xử lý mỗi ngày"
    highlights = product.get("highlights") or "thiết kế gọn nhẹ, bền đẹp và cực kỳ dễ dùng"
    style_desc = VISUAL_STYLE_PROMPTS.get(visual_style, VISUAL_STYLE_PROMPTS["3d_pixar"])

    if style == "honest_review":
        hook_title = f"Review thật món #{code} dưới {price}!"
        scenes = [
            {
                "index": 1,
                "role": "hook",
                "tag": "REVIEW THẬT",
                "headline": f"Có nên mua món #{code} này?",
                "narration": f"Mình từng nghĩ mấy món {cat.lower()} giá {price} chỉ dùng cho vui, cho tới khi thử em này.",
                "image_prompt": f"A young Vietnamese person looking skeptical at a cluttered home table, expressive face, {style_desc}",
                "use_product_card": False,
            },
            {
                "index": 2,
                "role": "pain",
                "tag": "VẤN ĐỀ THỰC TẾ",
                "headline": "Nỗi khổ quen thuộc mỗi ngày",
                "narration": f"Trước đây {pain.rstrip('.')}, nhìn thôi đã thấy mệt rồi.",
                "image_prompt": f"Messy frustrating daily life scene showing home clutter and stress in warm indoor lighting, {style_desc}",
                "use_product_card": False,
            },
            {
                "index": 3,
                "role": "solution",
                "tag": "ĐIỂM ĂN TIỀN",
                "headline": f"Điểm sáng của {name[:30]}",
                "narration": f"Điểm mình ưng nhất là {highlights.rstrip('.')}. Dùng xong thấy gọn gàng hẳn ra.",
                "image_prompt": f"Clean organized cozy modern Vietnamese room glowing with warm sunlight, happy satisfied mood, {style_desc}",
                "use_product_card": True,
            },
            {
                "index": 4,
                "role": "cta",
                "tag": f"MÃ #{code} · DEAL HỜI",
                "headline": f"Chỉ khoảng {price} · Xem mã #{code}",
                "narration": f"Giá đang sale chỉ khoảng {price}. Mình để sẵn ở mã số {code} trên bio và bình luận ghim nhé!",
                "image_prompt": f"Bright cheerful aesthetic desk with warm golden rim light and shopping excitement vibe, {style_desc}",
                "use_product_card": True,
            },
        ]
    elif style == "life_hack":
        hook_title = f"Mẹo nhỏ đổi hẳn góc nhà với {price}"
        scenes = [
            {
                "index": 1,
                "role": "hook",
                "tag": "MẸO HAY MỖI NGÀY",
                "headline": "Đừng bỏ qua mẹo nhỏ này!",
                "narration": f"Ai đang đau đầu vì {pain.rstrip('.')} thì xem ngay mẹo nhỏ cực gọn này nha.",
                "image_prompt": f"Expressive young person having a lightbulb aha moment in a modern apartment, {style_desc}",
                "use_product_card": False,
            },
            {
                "index": 2,
                "role": "pain",
                "tag": "TRƯỚC & SAU",
                "headline": "Chỉ cần đổi đúng 1 món",
                "narration": f"Thay vì tốn tiền triệu sửa lại cả góc phòng, bạn chỉ cần dùng {name} là giải quyết gọn luôn.",
                "image_prompt": f"Split contrast vibe from messy room to neat minimalist aesthetic space, bright daylight, {style_desc}",
                "use_product_card": False,
            },
            {
                "index": 3,
                "role": "solution",
                "tag": "ƯU ĐIỂM NỔI BẬT",
                "headline": "Gọn, bền, ai cũng dùng được",
                "narration": f"Em này có {highlights.rstrip('.')}. Mua một lần dùng cực kỳ lâu bền.",
                "image_prompt": f"Cozy neat room with organized accessories and pleasant ambient light, {style_desc}",
                "use_product_card": True,
            },
            {
                "index": 4,
                "role": "cta",
                "tag": f"LƯU NGAY MÃ #{code}",
                "headline": f"Link chuẩn ở mã #{code} ({price})",
                "narration": f"Mình đã gắn sẵn link Shopee chính hãng tại mã số {code} ở bio và bình luận để bạn xem cho tiện nhé!",
                "image_prompt": f"Vibrant lifestyle aesthetic background with warm orange glow, {style_desc}",
                "use_product_card": True,
            },
        ]
    elif style == "flash_deal":
        hook_title = f"Săn deal #{code} giá chỉ {price}!"
        scenes = [
            {
                "index": 1,
                "role": "hook",
                "tag": "SĂN DEAL HOT",
                "headline": f"Deal ngon khó tin chỉ {price}!",
                "narration": f"Không đùa đâu, món {cat.lower()} siêu tiện này đang giảm sâu còn có {price} thôi mọi người ơi!",
                "image_prompt": f"Excited young shopper amazed looking at glowing warm light, energetic vibrant colors, {style_desc}",
                "use_product_card": False,
            },
            {
                "index": 2,
                "role": "pain",
                "tag": "VÌ SAO AI CŨNG CẦN",
                "headline": "Giải quyết đúng chỗ ngứa",
                "narration": f"Nhà ai mà hay gặp cảnh {pain.rstrip('.')} thì nhất định phải sắm ngay một chiếc.",
                "image_prompt": f"Everyday cluttered apartment problem scene turning clean and sparkling, {style_desc}",
                "use_product_card": False,
            },
            {
                "index": 3,
                "role": "solution",
                "tag": "CHI TIẾT SẢN PHẨM",
                "headline": name[:34],
                "narration": f"Điểm cộng lớn là {highlights.rstrip('.')}. Lượt mua và đánh giá năm sao cực kỳ cao.",
                "image_prompt": f"Clean modern studio display backdrop with warm sunlight rays, {style_desc}",
                "use_product_card": True,
            },
            {
                "index": 4,
                "role": "cta",
                "tag": f"CHỐT ĐƠN MÃ #{code}",
                "headline": f"Vào Bio tìm mã #{code} ngay!",
                "narration": f"Deal dễ hết nhanh lắm, bấm ngay link ở bình luận hoặc tìm mã số {code} trên bio của mình nhé!",
                "image_prompt": f"Warm orange festive shopping ambiance abstract aesthetic, {style_desc}",
                "use_product_card": True,
            },
        ]
    else:  # story_pain (default — highest conversion!)
        hook_title = f"Biết sớm món #{code} này đã đỡ mệt!"
        scenes = [
            {
                "index": 1,
                "role": "hook",
                "tag": "CÂU CHUYỆN THẬT",
                "headline": "Ước gì biết món này sớm hơn!",
                "narration": f"Hồi trước ngày nào mình cũng phát bực vì {pain.rstrip('.')}.",
                "image_prompt": f"Relatable stressed young Vietnamese person looking at a messy home corner, expressive animated storytelling, {style_desc}",
                "use_product_card": False,
            },
            {
                "index": 2,
                "role": "pain",
                "tag": "TÌM RA CỨU TINH",
                "headline": "Cho tới khi thấy món này...",
                "narration": f"Tình cờ lướt thấy {name} giá có {price}, mình đặt thử về dùng mà bất ngờ luôn.",
                "image_prompt": f"Person unboxing a small parcel with eyes sparkling with delight in a cozy bright room, {style_desc}",
                "use_product_card": False,
            },
            {
                "index": 3,
                "role": "solution",
                "tag": "GIẢI PHÁP CỰC GỌN",
                "headline": "Đúng kiểu nhỏ mà có võ!",
                "narration": f"Em nó có {highlights.rstrip('.')}. Góc nhà gọn gàng sạch sẽ hơn hẳn chỉ sau 5 phút.",
                "image_prompt": f"Super neat cozy aesthetic living space bathed in warm afternoon light, happy peaceful mood, {style_desc}",
                "use_product_card": True,
            },
            {
                "index": 4,
                "role": "cta",
                "tag": f"XEM MÃ #{code}",
                "headline": f"Chỉ {price} · Tìm mã #{code} ở Bio",
                "narration": f"Ai muốn gọn gàng giống mình thì bấm link ở bình luận ghim, hoặc tìm mã số {code} trên trang bio nhé!",
                "image_prompt": f"Warm golden sunset aesthetic cozy room glow, {style_desc}",
                "use_product_card": True,
            },
        ]

    return {
        "hook_title": hook_title,
        "engine": "offline_smart",
        "scenes": scenes,
    }


def generate_script(
    product: dict[str, Any],
    style: str = "story_pain",
    visual_style: str = "3d_pixar",
    settings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a 4-scene vertical affiliate video script using Gemini or offline smart templates."""
    settings = settings or {}
    api_key = (settings.get("gemini_api_key") or "").strip()
    if not api_key:
        return _offline_script(product, style, visual_style)

    code = str(product.get("code") or "01").lstrip("#")
    style_desc = VISUAL_STYLE_PROMPTS.get(visual_style, VISUAL_STYLE_PROMPTS["3d_pixar"])
    model_name = (settings.get("gemini_text_model") or "gemini-4-hydrogen").strip()

    prompt = f"""Bạn là chuyên gia viết kịch bản video ngắn TikTok & Facebook Reels làm Shopee Affiliate tỷ lệ chuyển đổi cao tại Việt Nam.

Thông tin sản phẩm:
- Mã sản phẩm: #{code}
- Tên sản phẩm: {product.get('name', '')}
- Danh mục: {product.get('category', '')}
- Giá sale: {product.get('price', '')} (giá gốc: {product.get('original_price', '')})
- Nỗi đau khách hàng: {product.get('pain_point', '')}
- Điểm nổi bật: {product.get('highlights', '')}
- Phong cách kịch bản: {style} (story_pain = kể chuyện nỗi đau → giải cứu; honest_review = review thẳng thắn; life_hack = mẹo vặt đời sống; flash_deal = săn deal giá hời)

Yêu cầu nghiêm ngặt:
1. Viết ĐÚNG 4 cảnh ngắn gọn (tổng thời lượng đọc khoảng 25–35 giây):
   - Cảnh 1 (role: "hook", use_product_card: false): Câu mở đầu 3 giây giữ chân cực mạnh, giọng nói tự nhiên kiểu người Việt chia sẻ thật.
   - Cảnh 2 (role: "pain", use_product_card: false): Đánh trúng nỗi đau / tình huống đời sống ai cũng gặp.
   - Cảnh 3 (role: "solution", use_product_card: true): Giới thiệu sản phẩm + điểm ăn tiền thật sự (không nói quá lố, không cam kết y tế).
   - Cảnh 4 (role: "cta", use_product_card: true): Nhắc giá tham khảo + kêu gọi xem link Shopee ở bình luận ghim hoặc tìm mã số {code} ở link Bio.
2. Mỗi cảnh:
   - `narration`: 16–26 từ tiếng Việt tự nhiên để đọc TTS (không dùng emoji, không viết ký tự `#` trong lời đọc, viết thành "mã số {code}").
   - `headline`: tiêu đề ngắn tối đa 34 ký tự để hiện trên màn hình.
   - `tag`: nhãn ngắn 2–4 từ IN HOA.
   - `image_prompt`: prompt tiếng Anh chi tiết mô tả bối cảnh minh họa (KHÔNG chứa chữ/text trong ảnh), kết thúc bằng phong cách: "{style_desc}".
3. Chỉ trả về JSON hợp lệ duy nhất theo cấu trúc:
{{
  "hook_title": "tiêu đề ngắn tối đa 42 ký tự",
  "scenes": [
    {{
      "index": 1,
      "role": "hook",
      "tag": "MỞ ĐẦU",
      "headline": "...",
      "narration": "...",
      "image_prompt": "...",
      "use_product_card": false
    }}
  ]
}}"""

    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        interaction = client.interactions.create(
            model=model_name,
            input=prompt,
        )
        parsed = _extract_json_block(interaction.output_text or "")
        if parsed and isinstance(parsed.get("scenes"), list) and len(parsed["scenes"]) >= 3:
            normalized = []
            for idx, sc in enumerate(parsed["scenes"][:5], start=1):
                normalized.append(
                    {
                        "index": idx,
                        "role": str(sc.get("role") or ("cta" if idx == len(parsed["scenes"]) else "story")),
                        "tag": str(sc.get("tag") or f"CẢNH {idx}").upper()[:28],
                        "headline": str(sc.get("headline") or "").strip()[:56],
                        "narration": str(sc.get("narration") or "").strip(),
                        "image_prompt": str(sc.get("image_prompt") or style_desc).strip(),
                        "use_product_card": bool(sc.get("use_product_card", idx >= 3)),
                    }
                )
            return {
                "hook_title": str(parsed.get("hook_title") or product.get("name", ""))[:56],
                "engine": f"gemini:{model_name}",
                "scenes": normalized,
            }
    except Exception:
        pass

    return _offline_script(product, style, visual_style)


def _create_fallback_art(
    out_path: Path,
    headline: str,
    tag: str,
    scene_index: int,
) -> Path:
    """Create a sleek gradient studio graphic if AI image APIs are unavailable."""
    w, h = 1080, 1920
    palettes = [
        ((24, 18, 43), (238, 77, 45), (255, 168, 76)),
        ((15, 28, 46), (34, 148, 226), (92, 225, 230)),
        ((28, 16, 38), (190, 56, 130), (255, 132, 92)),
        ((18, 32, 28), (24, 168, 120), (248, 196, 72)),
    ]
    c1, c2, c3 = palettes[(scene_index - 1) % len(palettes)]

    img = Image.new("RGB", (w, h), c1)
    draw = ImageDraw.Draw(img)

    # Vertical smooth gradient
    for y in range(h):
        t = y / h
        r = int(c1[0] * (1 - t * 0.55) + c2[0] * (t * 0.55))
        g = int(c1[1] * (1 - t * 0.55) + c2[1] * (t * 0.55))
        b = int(c1[2] * (1 - t * 0.55) + c2[2] * (t * 0.55))
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Decorative soft circles
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse([(-180, 260), (620, 1060)], fill=(c3[0], c3[1], c3[2], 55))
    od.ellipse([(480, 900), (1260, 1680)], fill=(255, 255, 255, 35))
    od.ellipse([(140, 620), (940, 1420)], outline=(255, 255, 255, 45), width=4)
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    # Subtle center visual motif
    draw = ImageDraw.Draw(img)
    font_path = find_vietnamese_font(bold=True)
    if font_path:
        f_big = ImageFont.truetype(font_path, 58)
        f_tag = ImageFont.truetype(font_path, 34)
    else:
        f_big = ImageFont.load_default()
        f_tag = ImageFont.load_default()

    # Center decorative card
    card_box = (110, 690, w - 110, 1200)
    card_ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card_ov)
    cd.rounded_rectangle(card_box, radius=42, fill=(14, 16, 26, 175), outline=(255, 255, 255, 60), width=3)
    img = Image.alpha_composite(img.convert("RGBA"), card_ov).convert("RGB")
    draw = ImageDraw.Draw(img)

    draw.text((w // 2, 775), tag.upper(), font=f_tag, fill=c3, anchor="mm")
    lines = textwrap.wrap(headline or "Shopee Affiliate AI", width=22)[:3]
    y_cur = 890
    for line in lines:
        draw.text((w // 2, y_cur), line, font=f_big, fill=(255, 255, 255), anchor="mm")
        y_cur += 78

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG")
    return out_path


def generate_scene_image(
    prompt: str,
    out_path: Path,
    headline: str,
    tag: str,
    scene_index: int,
    image_mode: str = "auto",  # auto | gemini | pollinations | styled_card
    settings: dict[str, Any] | None = None,
) -> tuple[Path, str]:
    """Generate a 9:16 AI scene image with graceful fallbacks. Returns (path, source_label)."""
    settings = settings or {}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    api_key = (settings.get("gemini_api_key") or "").strip()
    image_model = (settings.get("gemini_image_model") or "gemini-nano-banana-2.1").strip()

    # 1. Try Gemini Nano Banana 2.1 when API key is configured
    if image_mode in ("auto", "gemini") and api_key:
        try:
            from google import genai

            client = genai.Client(api_key=api_key)
            interaction = client.interactions.create(
                model=image_model,
                input=prompt,
                response_format={
                    "type": "image",
                    "aspect_ratio": "9:16",
                    "image_size": "1K",
                },
            )
            out_img = getattr(interaction, "output_image", None)
            if out_img and getattr(out_img, "data", None):
                raw_data = out_img.data
                img_bytes = raw_data if isinstance(raw_data, (bytes, bytearray)) else base64.b64decode(raw_data)
                im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
                im.save(out_path, "PNG")
                return out_path, f"gemini:{image_model}"
        except Exception:
            if image_mode == "gemini":
                pass  # fallback below

    # 2. Try free Pollinations.ai image generation
    if image_mode in ("auto", "pollinations"):
        try:
            encoded = urllib.parse.quote(prompt[:420], safe="")
            seed = random.randint(1000, 999999)
            url = (
                f"https://image.pollinations.ai/prompt/{encoded}"
                f"?width=768&height=1344&nologo=true&enhance=true&seed={seed}"
            )
            resp = requests.get(
                url,
                timeout=22,
                headers={"User-Agent": "ShopeeAffAIStudio/1.0"},
            )
            if resp.status_code == 200 and len(resp.content) > 12_000:
                im = Image.open(io.BytesIO(resp.content)).convert("RGB")
                im.save(out_path, "PNG")
                return out_path, "pollinations_free"
        except Exception:
            pass

    # 3. Always-available styled studio graphic fallback
    _create_fallback_art(out_path, headline=headline, tag=tag, scene_index=scene_index)
    return out_path, "styled_card"
