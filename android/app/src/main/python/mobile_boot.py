"""Android entry point: configure writable paths, then run the FastAPI app."""
from __future__ import annotations

import os
from pathlib import Path


def configure(data_dir: str, frontend_dir: str = "") -> None:
    root = Path(data_dir)
    for name in (
        "database", "storage", "storage/originals", "storage/derivatives",
        "storage/thumbnails", "storage/temp", "storage/incoming",
        "exports", "backups", "logs", "models", "tools",
    ):
        (root / name).mkdir(parents=True, exist_ok=True)

    os.environ["BPI_DATA_DIR"] = str(root)
    if frontend_dir:
        os.environ["BPI_FRONTEND_DIST"] = frontend_dir
    os.environ.setdefault("BPI_HOST", "127.0.0.1")
    os.environ.setdefault("BPI_PORT", "8722")
    os.environ.setdefault("BPI_ANDROID_OCR", "1")
    os.environ.setdefault("BPI_OCR_ENGINE", "tesseract")
    os.environ.setdefault("BPI_OCR_WORKERS", "1")
    os.environ.setdefault("BPI_IMAGE_WORKERS", "1")
    os.environ.setdefault("BPI_MIN_FREE_GB_AFTER_EXTRACT", "0.5")
    os.environ.pop("BPI_DISABLE_WORKER", None)


def run() -> None:
    import uvicorn

    from app.main import app

    host = os.environ.get("BPI_HOST", "127.0.0.1")
    port = int(os.environ.get("BPI_PORT", "8722"))
    uvicorn.run(app, host=host, port=port, log_level="info", access_log=False)
