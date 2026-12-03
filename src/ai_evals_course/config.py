"""Configuración explícita, rutas y versiones narrables."""

from __future__ import annotations

import os
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = PROJECT_ROOT / "data"
ARTIFACTS_ROOT = PROJECT_ROOT / "artifacts"
CACHE_ROOT = PROJECT_ROOT / ".cache"
COORD_ROOT = PROJECT_ROOT / ".coord"
MACHINE_HEAVY_LOCK = Path(r"C:\Users\rotci\Documents\AI\_locks\heavy.lock")
VIDEO_ASSETS_ROOT = PROJECT_ROOT.parent / "AI-academy-n-coach" / "video-studio" / "assets" / "ev-es"

OPENAI_MODEL = "gpt-6-luna"
EMBEDDING_MODEL = "text-embedding-3-small"
COURSE_HARD_CAP_USD = 1.50

os.environ.setdefault("UV_CACHE_DIR", str(CACHE_ROOT / "uv"))
os.environ.setdefault("UV_PYTHON_DOWNLOADS", "never")
os.environ.setdefault("DEEPEVAL_DISABLE_DOTENV", "1")
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "1")
os.environ.setdefault("DEEPEVAL_AUTO_TRACE", "0")
os.environ.setdefault("CONFIDENT_OPEN_BROWSER", "0")


def available_memory_mb() -> float:
    """Devuelve RAM disponible sin depender de Get-Counter."""
    try:
        import psutil

        return psutil.virtual_memory().available / (1024 * 1024)
    except Exception:
        return -1.0


def package_versions() -> dict[str, str]:
    names = (
        "ai-evals-course",
        "langgraph",
        "pydantic",
        "openai",
        "ragas",
        "deepeval",
        "langfuse",
        "langsmith",
        "grpcio",
        "pytest",
        "ruff",
    )
    result: dict[str, str] = {}
    for name in names:
        try:
            result[name] = version(name)
        except PackageNotFoundError:
            result[name] = "not-installed"
    return result


# Rutas opcionales del autor. Van al final para no mover las líneas que muestran
# los videos; estas definiciones reemplazan a las de arriba. Sin estas variables el
# repo no escribe fuera de su carpeta: el lock vive en `.coord/` y no hay espejo.
#   COURSE_HEAVY_LOCK     lock compartido de máquina (activa además la puerta de RAM)
#   COURSE_STUDIO_ASSETS  carpeta del estudio de video que recibe el espejo editorial
MACHINE_HEAVY_LOCK = Path(os.getenv("COURSE_HEAVY_LOCK", "").strip() or COORD_ROOT / "heavy.lock")
_studio_assets = os.getenv("COURSE_STUDIO_ASSETS", "").strip()
VIDEO_ASSETS_ROOT: Path | None = Path(_studio_assets).expanduser() if _studio_assets else None
