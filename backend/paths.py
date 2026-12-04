from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_resource_dir() -> Path:
    """Directory containing bundled read-only assets (web/index.html, etc.)."""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def get_app_root() -> Path:
    """Directory where the .exe (or app.py) lives."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_data_dir() -> Path:
    """Writable directory for database, uploads, generated videos, and Bio site."""
    env_override = os.environ.get("SHOPEE_AFF_DATA_DIR")
    base = Path(env_override) if env_override else (get_app_root() / "studio_data")
    base.mkdir(parents=True, exist_ok=True)
    return base


def ensure_dirs() -> dict[str, Path]:
    data = get_data_dir()
    dirs = {
        "data": data,
        "uploads": data / "uploads",
        "videos": data / "output" / "videos",
        "work": data / "work",
        "bio": data / "output" / "bio-site",
        "bgm": data / "bgm",
    }
    for p in dirs.values():
        p.mkdir(parents=True, exist_ok=True)
    return dirs


def find_ffmpeg(custom_path: str = "") -> str | None:
    """Locate ffmpeg executable on Windows or PATH."""
    candidates: list[str] = []
    if custom_path and custom_path.strip():
        candidates.append(custom_path.strip().strip('"'))

    # Next to exe / app root
    for name in ("ffmpeg.exe", "ffmpeg"):
        local = get_app_root() / name
        if local.exists():
            candidates.append(str(local))
        local_bin = get_app_root() / "bin" / name
        if local_bin.exists():
            candidates.append(str(local_bin))

    which_ff = shutil.which("ffmpeg")
    if which_ff:
        candidates.append(which_ff)

    # Common WinGet install location
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        winget_root = Path(local_app) / "Microsoft" / "WinGet" / "Packages"
        if winget_root.exists():
            for exe in winget_root.glob("Gyan.FFmpeg*/*/bin/ffmpeg.exe"):
                candidates.append(str(exe))

    for c in candidates:
        if c and Path(c).exists():
            return str(Path(c).resolve())
    return None


def find_vietnamese_font(bold: bool = True) -> str:
    """Return path to a clean Vietnamese-capable TTF font on Windows."""
    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    preferred = (
        ["segoeuib.ttf", "arialbd.ttf", "tahomabd.ttf", "calibrib.ttf", "segoeui.ttf", "arial.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "tahoma.ttf", "calibri.ttf"]
    )
    for fname in preferred:
        fp = win_fonts / fname
        if fp.exists():
            return str(fp)
    # Fallback scan
    for fp in win_fonts.glob("*.ttf"):
        return str(fp)
    return ""
