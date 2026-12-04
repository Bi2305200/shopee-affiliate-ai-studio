from __future__ import annotations

import os
import threading
import uuid
from pathlib import Path
from typing import Any

import requests
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from .ai_engine import generate_script
from .distributor import build_bio_site, generate_social_pack, publish_to_facebook_page
from .paths import ensure_dirs, find_ffmpeg, get_resource_dir
from .store import StudioStore
from .video_engine import render_affiliate_video

store = StudioStore()
dirs = ensure_dirs()

app = FastAPI(title="Shopee Affiliate AI Studio", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory background job tracker
_JOBS: dict[str, dict[str, Any]] = {}
_JOBS_LOCK = threading.RLock()


class ScriptRequest(BaseModel):
    product_id: str
    style: str = "story_pain"
    visual_style: str = "3d_pixar"


class RenderRequest(BaseModel):
    product_id: str
    script: dict[str, Any]
    voice: str = "vi-VN-HoaiMyNeural"
    speed: str = "+12%"
    image_mode: str = "auto"
    bgm_style: str = "upbeat"


class ImageUrlRequest(BaseModel):
    url: str


class FacebookPublishRequest(BaseModel):
    video_filename: str
    caption: str
    pinned_comment: str = ""


class OpenFolderRequest(BaseModel):
    target: str = "videos"  # videos | bio | data


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_path = get_resource_dir() / "web" / "index.html"
    if not html_path.exists():
        raise HTTPException(404, f"Không tìm thấy giao diện tại {html_path}")
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


@app.get("/api/status")
def api_status() -> dict[str, Any]:
    s = store.get_settings()
    ff = find_ffmpeg(s.get("ffmpeg_path", ""))
    bio_index = dirs["bio"] / "index.html"
    return {
        "ok": True,
        "ffmpeg_found": bool(ff),
        "ffmpeg_path": ff or "",
        "gemini_configured": bool((s.get("gemini_api_key") or "").strip()),
        "fb_configured": bool((s.get("fb_page_id") or "").strip() and (s.get("fb_page_token") or "").strip()),
        "product_count": len(store.list_products()),
        "video_count": len(store.list_videos()),
        "bio_built": bio_index.exists(),
        "data_dir": str(dirs["data"]),
        "videos_dir": str(dirs["videos"]),
        "bio_dir": str(dirs["bio"]),
    }


@app.get("/api/settings")
def api_get_settings() -> dict[str, Any]:
    return store.get_settings()


@app.post("/api/settings")
def api_save_settings(payload: dict[str, Any]) -> dict[str, Any]:
    updated = store.update_settings(payload)
    # Rebuild bio site automatically when settings change
    build_bio_site(store.list_products(), updated)
    return updated


@app.get("/api/products")
def api_list_products() -> list[dict[str, Any]]:
    return store.list_products()


@app.post("/api/products")
def api_upsert_product(payload: dict[str, Any]) -> dict[str, Any]:
    if not str(payload.get("name") or "").strip():
        raise HTTPException(400, "Tên sản phẩm không được để trống.")
    rec = store.upsert_product(payload)
    build_bio_site(store.list_products(), store.get_settings())
    return rec


@app.delete("/api/products/{product_id}")
def api_delete_product(product_id: str) -> dict[str, Any]:
    ok = store.delete_product(product_id)
    if not ok:
        raise HTTPException(404, "Không tìm thấy sản phẩm.")
    build_bio_site(store.list_products(), store.get_settings())
    return {"deleted": True}


@app.post("/api/products/{product_id}/upload-image")
async def api_upload_product_image(product_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    prod = store.get_product(product_id)
    if not prod:
        raise HTTPException(404, "Không tìm thấy sản phẩm.")
    ext = Path(file.filename or "img.jpg").suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        ext = ".jpg"
    fname = f"{product_id}_{uuid.uuid4().hex[:6]}{ext}"
    dst = dirs["uploads"] / fname
    content = await file.read()
    dst.write_bytes(content)
    prod["local_image"] = fname
    updated = store.upsert_product(prod)
    build_bio_site(store.list_products(), store.get_settings())
    return updated


@app.post("/api/products/{product_id}/fetch-image")
def api_fetch_product_image(product_id: str, req: ImageUrlRequest) -> dict[str, Any]:
    prod = store.get_product(product_id)
    if not prod:
        raise HTTPException(404, "Không tìm thấy sản phẩm.")
    url = req.url.strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(400, "URL ảnh không hợp lệ.")
    try:
        r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        fname = f"{product_id}_{uuid.uuid4().hex[:6]}.jpg"
        (dirs["uploads"] / fname).write_bytes(r.content)
        prod["image_url"] = url
        prod["local_image"] = fname
        updated = store.upsert_product(prod)
        build_bio_site(store.list_products(), store.get_settings())
        return updated
    except Exception as exc:
        raise HTTPException(400, f"Không tải được ảnh từ URL: {exc}") from exc


@app.post("/api/script/generate")
def api_generate_script(req: ScriptRequest) -> dict[str, Any]:
    prod = store.get_product(req.product_id)
    if not prod:
        raise HTTPException(404, "Không tìm thấy sản phẩm.")
    return generate_script(
        product=prod,
        style=req.style,
        visual_style=req.visual_style,
        settings=store.get_settings(),
    )


@app.post("/api/video/render")
def api_start_render(req: RenderRequest) -> dict[str, Any]:
    prod = store.get_product(req.product_id)
    if not prod:
        raise HTTPException(404, "Không tìm thấy sản phẩm.")

    job_id = f"job_{uuid.uuid4().hex[:10]}"
    with _JOBS_LOCK:
        _JOBS[job_id] = {
            "id": job_id,
            "status": "running",
            "progress": 2,
            "message": "Đang khởi tạo tiến trình render...",
            "result": None,
            "error": None,
        }

    settings = store.get_settings()
    opts = {
        "voice": req.voice,
        "speed": req.speed,
        "image_mode": req.image_mode,
        "bgm_style": req.bgm_style,
    }

    def _worker() -> None:
        def _cb(pct: int, msg: str) -> None:
            with _JOBS_LOCK:
                if job_id in _JOBS:
                    _JOBS[job_id]["progress"] = pct
                    _JOBS[job_id]["message"] = msg

        try:
            res = render_affiliate_video(
                product=prod,
                script=req.script,
                options=opts,
                settings=settings,
                progress_cb=_cb,
            )
            saved = store.add_video_record(res)
            with _JOBS_LOCK:
                _JOBS[job_id]["status"] = "done"
                _JOBS[job_id]["progress"] = 100
                _JOBS[job_id]["message"] = "Render hoàn tất!"
                _JOBS[job_id]["result"] = saved
        except Exception as exc:
            with _JOBS_LOCK:
                _JOBS[job_id]["status"] = "error"
                _JOBS[job_id]["error"] = str(exc)
                _JOBS[job_id]["message"] = f"Lỗi: {exc}"

    threading.Thread(target=_worker, daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def api_job_status(job_id: str) -> dict[str, Any]:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "Không tìm thấy tiến trình.")
    return job


@app.get("/api/videos")
def api_list_videos() -> list[dict[str, Any]]:
    return store.list_videos()


@app.delete("/api/videos/{video_id}")
def api_delete_video(video_id: str) -> dict[str, Any]:
    target = store.delete_video_record(video_id)
    if not target:
        raise HTTPException(404, "Không tìm thấy video.")
    for key in ("filename", "thumb_filename"):
        fn = target.get(key)
        if fn:
            p = dirs["videos"] / fn
            if p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass
    return {"deleted": True}


@app.post("/api/bio/build")
def api_build_bio() -> dict[str, Any]:
    return build_bio_site(store.list_products(), store.get_settings())


@app.get("/api/social-pack/{product_id}")
def api_social_pack(product_id: str) -> dict[str, Any]:
    prod = store.get_product(product_id)
    if not prod:
        raise HTTPException(404, "Không tìm thấy sản phẩm.")
    return generate_social_pack(prod, store.get_settings())


@app.post("/api/facebook/publish")
def api_fb_publish(req: FacebookPublishRequest) -> dict[str, Any]:
    s = store.get_settings()
    video_path = dirs["videos"] / Path(req.video_filename).name
    try:
        return publish_to_facebook_page(
            video_path=video_path,
            caption=req.caption,
            pinned_comment=req.pinned_comment,
            page_id=s.get("fb_page_id", ""),
            page_token=s.get("fb_page_token", ""),
        )
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/open-folder")
def api_open_folder(req: OpenFolderRequest) -> dict[str, Any]:
    target_map = {
        "videos": dirs["videos"],
        "bio": dirs["bio"],
        "data": dirs["data"],
    }
    folder = target_map.get(req.target, dirs["videos"])
    folder.mkdir(parents=True, exist_ok=True)
    try:
        if hasattr(os, "startfile"):
            os.startfile(str(folder))
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc
    return {"opened": str(folder)}


@app.get("/media/videos/{filename}")
def serve_video(filename: str) -> FileResponse:
    fp = dirs["videos"] / Path(filename).name
    if not fp.exists():
        raise HTTPException(404, "Video không tồn tại.")
    return FileResponse(fp)


@app.get("/media/uploads/{filename}")
def serve_upload(filename: str) -> FileResponse:
    fp = dirs["uploads"] / Path(filename).name
    if not fp.exists():
        raise HTTPException(404, "Ảnh không tồn tại.")
    return FileResponse(fp)


@app.get("/bio-preview")
@app.get("/bio-preview/{subpath:path}")
def serve_bio_preview(subpath: str = "index.html") -> FileResponse:
    bio_root = dirs["bio"]
    if not (bio_root / "index.html").exists():
        build_bio_site(store.list_products(), store.get_settings())
    rel = subpath.strip("/") or "index.html"
    fp = (bio_root / rel).resolve()
    if not str(fp).startswith(str(bio_root.resolve())) or not fp.exists():
        raise HTTPException(404, "File Bio Link không tồn tại.")
    return FileResponse(fp)
