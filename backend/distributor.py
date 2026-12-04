from __future__ import annotations

import html
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

from .paths import ensure_dirs


def build_bio_site(products: list[dict[str, Any]], settings: dict[str, Any]) -> dict[str, Any]:
    """Generate a ready-to-deploy mobile-first Bio Link Mini-Shop HTML site."""
    dirs = ensure_dirs()
    bio_dir = dirs["bio"]
    assets_dir = bio_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    channel_name = settings.get("channel_name") or "Góc Săn Deal Thông Minh"
    handle = settings.get("channel_handle") or "@gocsandeal.vn"
    tagline = settings.get("bio_tagline") or "Gõ mã # để tìm đúng link Shopee chính hãng!"
    theme = settings.get("bio_theme") or "shopee_orange"

    exported_items: list[dict[str, Any]] = []
    for p in products:
        img_rel = ""
        local_img = (p.get("local_image") or "").strip()
        if local_img:
            src = dirs["uploads"] / local_img
            if src.exists():
                dst = assets_dir / src.name
                shutil.copy2(src, dst)
                img_rel = f"assets/{src.name}"
        elif (p.get("image_url") or "").strip():
            img_rel = p["image_url"].strip()

        exported_items.append(
            {
                "code": str(p.get("code") or "01").lstrip("#"),
                "name": p.get("name") or "",
                "category": p.get("category") or "Khác",
                "price": p.get("price") or "",
                "original_price": p.get("original_price") or "",
                "badge": p.get("badge") or "Deal Hot",
                "url": p.get("affiliate_url") or "#",
                "image": img_rel,
            }
        )

    theme_vars = {
        "shopee_orange": {
            "bg": "#fff7f5",
            "card": "#ffffff",
            "text": "#1f232c",
            "muted": "#667085",
            "accent": "#ee4d2d",
            "accent2": "#ff7337",
            "border": "#f3dfd9",
        },
        "dark_neon": {
            "bg": "#0b0f19",
            "card": "#141b2d",
            "text": "#f3f6ff",
            "muted": "#9aa8c7",
            "accent": "#ff5722",
            "accent2": "#ffb300",
            "border": "#24304d",
        },
        "clean_mint": {
            "bg": "#f2fbf8",
            "card": "#ffffff",
            "text": "#152522",
            "muted": "#58706b",
            "accent": "#0d9488",
            "accent2": "#ee4d2d",
            "border": "#d6efe9",
        },
    }.get(theme, {})

    products_json = json.dumps(exported_items, ensure_ascii=False)
    updated_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    page_html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(channel_name)} — Link Sản Phẩm Chính Hãng</title>
  <style>
    :root {{
      --bg: {theme_vars['bg']};
      --card: {theme_vars['card']};
      --text: {theme_vars['text']};
      --muted: {theme_vars['muted']};
      --accent: {theme_vars['accent']};
      --accent2: {theme_vars['accent2']};
      --border: {theme_vars['border']};
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      padding: 20px 14px 64px;
    }}
    .wrap {{ max-width: 540px; margin: 0 auto; }}
    .hero {{
      text-align: center;
      padding: 26px 18px 22px;
      background: linear-gradient(135deg, var(--accent), var(--accent2));
      color: #fff;
      border-radius: 24px;
      box-shadow: 0 12px 30px rgba(238, 77, 45, 0.22);
      margin-bottom: 18px;
    }}
    .avatar {{
      width: 72px; height: 72px; border-radius: 50%;
      background: rgba(255,255,255,0.22);
      border: 3px solid rgba(255,255,255,0.75);
      display: grid; place-items: center;
      margin: 0 auto 12px; font-size: 30px; font-weight: 800;
    }}
    .hero h1 {{ font-size: 22px; font-weight: 800; margin-bottom: 4px; }}
    .hero .handle {{ opacity: 0.92; font-size: 13px; margin-bottom: 8px; }}
    .hero p {{ font-size: 14px; line-height: 1.45; opacity: 0.96; }}
    .search-box {{
      position: sticky; top: 10px; z-index: 20;
      background: var(--card);
      border: 2px solid var(--accent);
      border-radius: 16px;
      padding: 10px 14px;
      display: flex; align-items: center; gap: 10px;
      box-shadow: 0 8px 22px rgba(0,0,0,0.08);
      margin-bottom: 14px;
    }}
    .search-box input {{
      border: none; outline: none; background: transparent;
      color: var(--text); font-size: 15px; width: 100%; font-weight: 600;
    }}
    .cats {{
      display: flex; gap: 8px; overflow-x: auto; padding-bottom: 8px; margin-bottom: 12px;
    }}
    .cat-btn {{
      border: 1px solid var(--border); background: var(--card); color: var(--text);
      padding: 7px 14px; border-radius: 999px; font-size: 13px; font-weight: 600;
      cursor: pointer; white-space: nowrap;
    }}
    .cat-btn.active {{ background: var(--accent); color: #fff; border-color: var(--accent); }}
    .grid {{ display: flex; flex-direction: column; gap: 12px; }}
    .item {{
      display: flex; gap: 14px; align-items: center;
      background: var(--card); border: 1px solid var(--border);
      border-radius: 18px; padding: 12px;
      text-decoration: none; color: inherit;
      transition: transform .15s ease, box-shadow .15s ease;
    }}
    .item:hover {{ transform: translateY(-2px); box-shadow: 0 10px 24px rgba(0,0,0,0.08); }}
    .thumb {{
      width: 92px; height: 92px; border-radius: 14px; flex-shrink: 0;
      background: linear-gradient(135deg, rgba(238,77,45,0.14), rgba(255,152,0,0.14));
      display: grid; place-items: center; overflow: hidden; position: relative;
      font-weight: 800; color: var(--accent); font-size: 22px;
    }}
    .thumb img {{ width: 100%; height: 100%; object-fit: cover; }}
    .code-tag {{
      position: absolute; top: 6px; left: 6px;
      background: var(--accent); color: #fff; font-size: 11px; font-weight: 800;
      padding: 2px 7px; border-radius: 8px;
    }}
    .info {{ flex: 1; min-width: 0; }}
    .badge {{
      display: inline-block; font-size: 11px; font-weight: 700;
      color: var(--accent); background: rgba(238,77,45,0.12);
      padding: 2px 8px; border-radius: 6px; margin-bottom: 5px;
    }}
    .title {{
      font-size: 15px; font-weight: 700; line-height: 1.35;
      display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
      margin-bottom: 6px;
    }}
    .price-row {{ display: flex; align-items: baseline; gap: 8px; margin-bottom: 8px; }}
    .price {{ color: var(--accent); font-size: 17px; font-weight: 800; }}
    .orig {{ color: var(--muted); font-size: 12px; text-decoration: line-through; }}
    .cta {{
      display: inline-block; background: var(--accent); color: #fff;
      font-size: 12px; font-weight: 700; padding: 6px 12px; border-radius: 10px;
    }}
    .empty {{ text-align: center; padding: 36px 16px; color: var(--muted); }}
    footer {{ text-align: center; margin-top: 28px; font-size: 12px; color: var(--muted); }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <div class="avatar">{html.escape(channel_name[:1].upper())}</div>
      <h1>{html.escape(channel_name)}</h1>
      <div class="handle">{html.escape(handle)}</div>
      <p>{html.escape(tagline)}</p>
    </div>

    <div class="search-box">
      <span>🔍</span>
      <input id="q" type="text" placeholder="Nhập mã sản phẩm (vd: 01, 02) hoặc tên món..." autocomplete="off" />
    </div>

    <div id="cats" class="cats"></div>
    <div id="list" class="grid"></div>

    <footer>Cập nhật lúc {updated_str} · Tổng hợp bởi Shopee Affiliate AI Studio</footer>
  </div>

  <script>
    const PRODUCTS = {products_json};
    let activeCat = 'Tất cả';

    function renderCats() {{
      const cats = ['Tất cả', ...new Set(PRODUCTS.map(p => p.category || 'Khác'))];
      const box = document.getElementById('cats');
      box.innerHTML = cats.map(c =>
        `<button class="cat-btn ${{c === activeCat ? 'active' : ''}}" onclick="setCat('${{c.replace(/'/g, "\\\\'")}}')">${{c}}</button>`
      ).join('');
    }}

    function setCat(c) {{ activeCat = c; renderCats(); renderList(); }}

    function renderList() {{
      const q = (document.getElementById('q').value || '').trim().toLowerCase().replace(/^#/, '');
      const filtered = PRODUCTS.filter(p => {{
        const matchCat = activeCat === 'Tất cả' || p.category === activeCat;
        const matchQ = !q || p.code.toLowerCase().includes(q) || p.name.toLowerCase().includes(q) || p.category.toLowerCase().includes(q);
        return matchCat && matchQ;
      }});
      const box = document.getElementById('list');
      if (!filtered.length) {{
        box.innerHTML = '<div class="empty">Không tìm thấy mã sản phẩm phù hợp. Thử gõ số mã như <b>01</b> nhé!</div>';
        return;
      }}
      box.innerHTML = filtered.map(p => `
        <a class="item" href="${{p.url}}" target="_blank" rel="noopener noreferrer">
          <div class="thumb">
            ${{p.image ? `<img src="${{p.image}}" alt="${{p.name}}" loading="lazy" />` : `<span>#${{p.code}}</span>`}}
            <span class="code-tag">#${{p.code}}</span>
          </div>
          <div class="info">
            <span class="badge">${{p.badge}} · ${{p.category}}</span>
            <div class="title">${{p.name}}</div>
            <div class="price-row">
              <span class="price">${{p.price || 'Xem giá trên Shopee'}}</span>
              ${{p.original_price ? `<span class="orig">${{p.original_price}}</span>` : ''}}
            </div>
            <span class="cta">Mua trên Shopee →</span>
          </div>
        </a>
      `).join('');
    }}

    document.getElementById('q').addEventListener('input', renderList);
    // Support deep-link query like ?code=01
    const params = new URLSearchParams(location.search);
    if (params.get('code')) document.getElementById('q').value = params.get('code');
    renderCats();
    renderList();
  </script>
</body>
</html>
"""
    index_file = bio_dir / "index.html"
    index_file.write_text(page_html, encoding="utf-8")
    (bio_dir / ".nojekyll").write_text("", encoding="utf-8")

    return {
        "bio_dir": str(bio_dir),
        "index_file": str(index_file),
        "product_count": len(exported_items),
        "updated_at": updated_str,
    }


def generate_social_pack(product: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    """Generate algorithm-friendly captions & pinned comments for Facebook, Fanpage, and TikTok."""
    code = str(product.get("code") or "01").lstrip("#")
    name = product.get("name") or "Sản phẩm tiện ích"
    price = product.get("price") or "giá hời"
    orig = product.get("original_price") or ""
    cat = product.get("category") or "Gia dụng"
    pain = product.get("pain_point") or "góc nhà bừa bộn khó chịu mỗi ngày"
    highlights = product.get("highlights") or "gọn đẹp, bền và cực dễ dùng"
    aff_url = product.get("affiliate_url") or "[DÁN LINK SHOPEE AFFILIATE CỦA BẠN]"
    bio_url = (settings.get("bio_public_url") or "").strip()
    cat_tag = "".join(ch for ch in cat.lower() if ch.isalnum()) or "giadung"

    price_line = f"{price} (giá gốc {orig})" if orig else price
    bio_line = f"\n📌 Hoặc xem full list tại Bio (tìm mã #{code}): {bio_url}?code={code}" if bio_url else ""

    fb_reels_caption = (
        f"Ước gì biết tới món #{code} này sớm hơn 😅\n"
        f"Trước cứ khó chịu mãi vì {pain.rstrip('.')}. "
        f"Dùng thử em {name} ({price_line}) thấy gọn gàng hẳn ra!\n\n"
        f"👇 Link mua chính hãng mình để sẵn dưới BÌNH LUẬN GHIM nha!\n\n"
        f"#sandeal #shopeehaul #reviewcotam #{cat_tag} #meohaydoisong #reelsvn"
    )

    fb_pinned_comment = (
        f"🛒 Link Shopee chính hãng mã #{code} ({name}) đang sale {price}:\n"
        f"👉 {aff_url}"
        f"{bio_line}\n"
        f"Mọi người nhớ áp thêm mã Freeship Xtra lúc thanh toán nhé!"
    )

    fb_fanpage_post = (
        f"[GÓC REVIEW THẬT · MÃ #{code}]\n"
        f"Ai hay gặp tình trạng {pain.rstrip('.')} thì tham khảo ngay em {name} này nhé!\n\n"
        f"✅ Điểm ưng ý: {highlights.rstrip('.')}\n"
        f"💰 Giá tham khảo: {price_line}\n\n"
        f"Mình để link gian hàng uy tín ngay dưới bình luận đầu tiên để tránh bị bóp tương tác nhé 👇\n"
        f"#reviewshopee #giadungthongminh #{cat_tag} #sandeal"
    )

    tiktok_caption = (
        f"Biết sớm món #{code} này đã đỡ mất công bao nhiêu 😭 "
        f"Giá chỉ tầm {price}, tìm mã #{code} ở link đầu trang (Bio) nhé! "
        f"#tiktokmademebuyit #reviewshopee #{cat_tag} #sandeal #xuhuong"
    )

    return {
        "product_code": code,
        "fb_reels_caption": fb_reels_caption,
        "fb_pinned_comment": fb_pinned_comment,
        "fb_fanpage_post": fb_fanpage_post,
        "tiktok_caption": tiktok_caption,
    }


def publish_to_facebook_page(
    video_path: Path,
    caption: str,
    pinned_comment: str,
    page_id: str,
    page_token: str,
) -> dict[str, Any]:
    """Upload a video to the user's own Facebook Page via official Meta Graph API and auto-comment the affiliate link."""
    page_id = page_id.strip()
    page_token = page_token.strip()
    if not page_id or not page_token:
        raise ValueError("Vui lòng nhập Facebook Page ID và Page Access Token trong tab Cài đặt.")
    if not video_path.exists():
        raise FileNotFoundError(f"Không tìm thấy file video: {video_path}")

    upload_url = f"https://graph-video.facebook.com/v21.0/{page_id}/videos"
    with video_path.open("rb") as vf:
        resp = requests.post(
            upload_url,
            data={"description": caption, "access_token": page_token},
            files={"source": (video_path.name, vf, "video/mp4")},
            timeout=180,
        )
    data = resp.json()
    if resp.status_code >= 400 or "error" in data:
        err = data.get("error", {}).get("message", resp.text)
        raise RuntimeError(f"Facebook API từ chối đăng video: {err}")

    video_id = data.get("id", "")
    comment_id = ""
    if video_id and pinned_comment.strip():
        c_resp = requests.post(
            f"https://graph.facebook.com/v21.0/{video_id}/comments",
            data={"message": pinned_comment, "access_token": page_token},
            timeout=30,
        )
        c_data = c_resp.json()
        comment_id = c_data.get("id", "")

    return {
        "video_id": video_id,
        "comment_id": comment_id,
        "post_url": f"https://www.facebook.com/{video_id}" if video_id else "",
    }
