from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path

# PyInstaller --windowed sets sys.stdout and sys.stderr to None on Windows,
# which crashes uvicorn's logging formatter (isatty check) and print().
if sys.stdout is None or sys.stderr is None:
    _log_dir = (
        Path(sys.executable).resolve().parent / "studio_data"
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent / "studio_data"
    )
    _log_dir.mkdir(parents=True, exist_ok=True)
    _log_fp = (_log_dir / "app.log").open("a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = _log_fp
    if sys.stderr is None:
        sys.stderr = _log_fp

import uvicorn

from backend.distributor import build_bio_site
from backend.paths import ensure_dirs, find_ffmpeg
from backend.server import app, store


def find_free_port(preferred: int = 8788) -> int:
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 0


def run_desktop_launcher(url: str, server: uvicorn.Server) -> None:
    import tkinter as tk

    dirs = ensure_dirs()
    ff = find_ffmpeg(store.get_settings().get("ffmpeg_path", ""))

    root = tk.Tk()
    root.title("Shopee Affiliate AI Studio")
    root.geometry("460x325")
    root.resizable(False, False)
    root.configure(bg="#111521")

    def on_close() -> None:
        server.should_exit = True
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    header = tk.Frame(root, bg="#ee4d2d", height=64)
    header.pack(fill="x")
    tk.Label(
        header,
        text="SHOPEE AFFILIATE AI STUDIO",
        font=("Segoe UI", 14, "bold"),
        bg="#ee4d2d",
        fg="white",
    ).pack(pady=(12, 0))
    tk.Label(
        header,
        text="Tạo Video AI 9:16 + Bio Link + Đăng Đa Kênh FB & TikTok",
        font=("Segoe UI", 9),
        bg="#ee4d2d",
        fg="#ffece6",
    ).pack(pady=(0, 8))

    body = tk.Frame(root, bg="#111521", padx=22, pady=16)
    body.pack(fill="both", expand=True)

    status_txt = f"● Studio đang chạy tại: {url}"
    tk.Label(
        body,
        text=status_txt,
        font=("Segoe UI", 10, "bold"),
        bg="#111521",
        fg="#4ade80",
        anchor="w",
    ).pack(fill="x", pady=(0, 4))

    ff_txt = "✓ FFmpeg đã sẵn sàng" if ff else "⚠ Chưa tìm thấy FFmpeg (vào Cài đặt để chỉ đường dẫn)"
    tk.Label(
        body,
        text=ff_txt,
        font=("Segoe UI", 9),
        bg="#111521",
        fg="#94a3b8" if ff else "#fbbf24",
        anchor="w",
    ).pack(fill="x", pady=(0, 14))

    def mk_btn(text: str, bg: str, cmd) -> None:
        tk.Button(
            body,
            text=text,
            command=cmd,
            font=("Segoe UI", 10, "bold"),
            bg=bg,
            fg="white",
            activebackground=bg,
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            pady=8,
        ).pack(fill="x", pady=4)

    mk_btn("🚀 Mở Giao Diện Studio (Trình duyệt)", "#ee4d2d", lambda: webbrowser.open(url))
    mk_btn("🔗 Xem Thử Trang Bio Link", "#2563eb", lambda: webbrowser.open(f"{url}/bio-preview/"))
    mk_btn("📁 Mở Thư Mục Video & Dữ Liệu", "#334155", lambda: os.startfile(str(dirs["data"])))
    mk_btn("⛔ Tắt Ứng Dụng", "#991b1b", on_close)

    # Auto-open studio in default browser after brief server warmup
    root.after(700, lambda: webbrowser.open(url))
    root.mainloop()


def main() -> None:
    parser = argparse.ArgumentParser(description="Shopee Affiliate AI Studio")
    parser.add_argument("--port", type=int, default=8788)
    parser.add_argument("--headless", action="store_true", help="Run server without Tkinter GUI or browser popup")
    args = parser.parse_args()

    # Build initial Bio site on startup
    ensure_dirs()
    build_bio_site(store.list_products(), store.get_settings())

    port = find_free_port(args.port)
    url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(
        app=app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        log_config=None,
        access_log=False,
    )
    server = uvicorn.Server(config)

    if args.headless:
        print(f"Shopee Affiliate AI Studio running at {url}", flush=True)
        server.run()
        return

    t = threading.Thread(target=server.run, daemon=True)
    t.start()

    # Wait briefly for server socket to bind
    for _ in range(30):
        if server.started:
            break
        time.sleep(0.1)

    try:
        run_desktop_launcher(url, server)
    except Exception:
        webbrowser.open(url)
        try:
            while t.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            server.should_exit = True


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
