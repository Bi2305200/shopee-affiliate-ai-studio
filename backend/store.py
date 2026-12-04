from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from .paths import ensure_dirs

_LOCK = threading.RLock()


DEFAULT_SETTINGS: dict[str, Any] = {
    "channel_name": "Góc Săn Deal Thông Minh",
    "channel_handle": "@gocsandeal.vn",
    "bio_tagline": "Tổng hợp đồ gia dụng, phụ kiện & mẹo hay chính hãng Shopee — Gõ mã # để tìm nhanh!",
    "bio_theme": "shopee_orange",  # shopee_orange | dark_neon | clean_mint
    "bio_public_url": "https://Bi2305200.github.io/shopee-aff-bio/",
    "gemini_api_key": "",
    "gemini_text_model": "gemini-4-hydrogen",
    "gemini_image_model": "gemini-nano-banana-2.1",
    "default_voice": "vi-VN-HoaiMyNeural",
    "default_speed": "+12%",
    "ffmpeg_path": "",
    "fb_page_id": "",
    "fb_page_token": "",
}


SAMPLE_PRODUCTS: list[dict[str, Any]] = [
    {
        "id": "prod_01",
        "code": "01",
        "name": "Hộp Sắp Xếp Dây Sạc & Ổ Điện Chống Bụi Để Bàn",
        "category": "Gia dụng",
        "price": "79.000đ",
        "original_price": "149.000đ",
        "badge": "Bán chạy #1",
        "commission_note": "Hoa hồng Xtra ~12%",
        "affiliate_url": "https://s.shopee.vn/hay-dan-link-affiliate-cua-ban-tai-day-01",
        "pain_point": "Bàn làm việc lúc nào cũng rối tung dây sạc, vừa xấu vừa dễ bám bụi và nguy hiểm cho trẻ nhỏ.",
        "highlights": "Nhựa ABS dày dặn chịu nhiệt, có khe luồn dây thông minh, nắp gỗ thẩm mỹ đặt thêm điện thoại bên trên.",
        "image_url": "",
        "local_image": "",
        "created_at": "2026-12-04T09:00:00",
    },
    {
        "id": "prod_02",
        "code": "02",
        "name": "Máy Hút Bụi Mini Cầm Tay Không Dây Lực Hút Mạnh",
        "category": "Công nghệ",
        "price": "159.000đ",
        "original_price": "299.000đ",
        "badge": "Giảm 47%",
        "commission_note": "Hoa hồng Xtra ~15%",
        "affiliate_url": "https://s.shopee.vn/hay-dan-link-affiliate-cua-ban-tai-day-02",
        "pain_point": "Bụi bàn phím, vụn bánh trên giường hay kẽ ghế ô tô lau mãi không sạch, dùng máy to thì cồng kềnh.",
        "highlights": "Sạc Type-C tiện lợi, kèm 3 đầu hút khe và thổi bụi, lõi lọc HEPA rửa lại được nhiều lần.",
        "image_url": "",
        "local_image": "",
        "created_at": "2026-12-04T09:05:00",
    },
    {
        "id": "prod_03",
        "code": "03",
        "name": "Đèn Cảm Biến Chuyển Động Dán Tủ Quần Áo & Cầu Thang",
        "category": "Đời sống",
        "price": "45.000đ",
        "original_price": "89.000đ",
        "badge": "Deal hời",
        "commission_note": "Hoa hồng ~10%",
        "affiliate_url": "https://s.shopee.vn/hay-dan-link-affiliate-cua-ban-tai-day-03",
        "pain_point": "Ban đêm đi mở tủ quần áo hay đi cầu thang phải mò công tắc bật đèn lớn làm tỉnh giấc cả nhà.",
        "highlights": "Tự bật khi có người đi qua, tự tắt sau 20 giây, dán nam châm không cần khoan tường, sạc 1 lần dùng cả tháng.",
        "image_url": "",
        "local_image": "",
        "created_at": "2026-12-04T09:10:00",
    },
]


class StudioStore:
    def __init__(self) -> None:
        dirs = ensure_dirs()
        self.db_path: Path = dirs["data"] / "db.json"
        self._init_db()

    def _init_db(self) -> None:
        with _LOCK:
            if not self.db_path.exists():
                initial = {
                    "settings": dict(DEFAULT_SETTINGS),
                    "products": [dict(p) for p in SAMPLE_PRODUCTS],
                    "videos": [],
                }
                self._write_raw(initial)

    def _read_raw(self) -> dict[str, Any]:
        with _LOCK:
            try:
                data = json.loads(self.db_path.read_text(encoding="utf-8"))
            except Exception:
                data = {}
            settings = dict(DEFAULT_SETTINGS)
            settings.update(data.get("settings") or {})
            return {
                "settings": settings,
                "products": data.get("products") if isinstance(data.get("products"), list) else [],
                "videos": data.get("videos") if isinstance(data.get("videos"), list) else [],
            }

    def _write_raw(self, payload: dict[str, Any]) -> None:
        with _LOCK:
            tmp = self.db_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.db_path)

    # ---- Settings ----
    def get_settings(self) -> dict[str, Any]:
        return self._read_raw()["settings"]

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        with _LOCK:
            db = self._read_raw()
            for k, v in updates.items():
                if k in DEFAULT_SETTINGS:
                    db["settings"][k] = v
            self._write_raw(db)
            return db["settings"]

    # ---- Products ----
    def list_products(self) -> list[dict[str, Any]]:
        return self._read_raw()["products"]

    def get_product(self, product_id: str) -> dict[str, Any] | None:
        for p in self.list_products():
            if p.get("id") == product_id:
                return p
        return None

    def _next_code(self, products: list[dict[str, Any]]) -> str:
        nums = []
        for p in products:
            c = str(p.get("code", "")).strip().lstrip("#")
            if c.isdigit():
                nums.append(int(c))
        nxt = (max(nums) + 1) if nums else 1
        return f"{nxt:02d}"

    def upsert_product(self, item: dict[str, Any]) -> dict[str, Any]:
        with _LOCK:
            db = self._read_raw()
            products = db["products"]
            pid = item.get("id") or f"prod_{uuid.uuid4().hex[:8]}"
            existing_idx = next((i for i, p in enumerate(products) if p.get("id") == pid), None)

            code = str(item.get("code") or "").strip().lstrip("#")
            if not code:
                code = (
                    products[existing_idx]["code"]
                    if existing_idx is not None
                    else self._next_code(products)
                )

            record = {
                "id": pid,
                "code": code,
                "name": str(item.get("name") or "").strip(),
                "category": str(item.get("category") or "Gia dụng").strip(),
                "price": str(item.get("price") or "").strip(),
                "original_price": str(item.get("original_price") or "").strip(),
                "badge": str(item.get("badge") or "Deal hot").strip(),
                "commission_note": str(item.get("commission_note") or "").strip(),
                "affiliate_url": str(item.get("affiliate_url") or "").strip(),
                "pain_point": str(item.get("pain_point") or "").strip(),
                "highlights": str(item.get("highlights") or "").strip(),
                "image_url": str(item.get("image_url") or "").strip(),
                "local_image": str(item.get("local_image") or "").strip(),
                "created_at": (
                    products[existing_idx].get("created_at")
                    if existing_idx is not None
                    else datetime.now().isoformat(timespec="seconds")
                ),
            }

            if existing_idx is not None:
                products[existing_idx] = record
            else:
                products.insert(0, record)

            self._write_raw(db)
            return record

    def delete_product(self, product_id: str) -> bool:
        with _LOCK:
            db = self._read_raw()
            before = len(db["products"])
            db["products"] = [p for p in db["products"] if p.get("id") != product_id]
            if len(db["products"]) != before:
                self._write_raw(db)
                return True
            return False

    # ---- Videos ----
    def list_videos(self) -> list[dict[str, Any]]:
        return self._read_raw()["videos"]

    def add_video_record(self, rec: dict[str, Any]) -> dict[str, Any]:
        with _LOCK:
            db = self._read_raw()
            rec = dict(rec)
            rec.setdefault("id", f"vid_{uuid.uuid4().hex[:8]}")
            rec.setdefault("created_at", datetime.now().isoformat(timespec="seconds"))
            db["videos"].insert(0, rec)
            db["videos"] = db["videos"][:60]
            self._write_raw(db)
            return rec

    def delete_video_record(self, video_id: str) -> dict[str, Any] | None:
        with _LOCK:
            db = self._read_raw()
            target = next((v for v in db["videos"] if v.get("id") == video_id), None)
            if target:
                db["videos"] = [v for v in db["videos"] if v.get("id") != video_id]
                self._write_raw(db)
            return target
