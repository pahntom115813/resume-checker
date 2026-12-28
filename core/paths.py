"""
paths.py - Central path resolution for both source runs and PyInstaller EXEs.
"""

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    """Return True when running from a PyInstaller bundle."""
    return bool(getattr(sys, "frozen", False))


def get_app_dir() -> Path:
    """Directory containing bundled read-only app assets (app.py, core, data)."""
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def get_exe_dir() -> Path:
    """Directory where the executable (or project root) lives."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


APP_DIR = get_app_dir()
EXE_DIR = get_exe_dir()
DATA_DIR = APP_DIR / "data"
ASSETS_DIR = APP_DIR / "assets"


def get_bundled_models_dir() -> Path:
    """Read-only models directory shipped next to or inside the app."""
    next_to_exe = EXE_DIR / "models"
    if next_to_exe.exists():
        return next_to_exe
    return APP_DIR / "models"


def get_cache_models_dir() -> Path:
    """Writable directory for downloaded models."""
    if is_frozen():
        local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home())
        target = Path(local_app_data) / "AI_Resume_Checker" / "models"
    else:
        target = EXE_DIR / "models"
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return target


def find_model_dir(model_name: str) -> Path | None:
    """Locate a model folder across EXE folder, bundled _MEIPASS, and writable cache."""
    candidates = [
        EXE_DIR / "models" / model_name,
        APP_DIR / "models" / model_name,
        get_cache_models_dir() / model_name,
    ]
    for path in candidates:
        if path.is_dir():
            return path
    return None
