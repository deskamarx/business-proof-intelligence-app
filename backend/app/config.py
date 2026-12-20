"""Application configuration.

Runtime configuration is read from environment variables (prefix ``BPI_``) and
an optional ``.env`` file.  Paths default to a project-root layout so the
application is fully portable on Windows.
"""
from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

from pydantic import BaseSettings, Field


def _running_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _bundle_root() -> Path:
    """Read-only application payload (frontend, tools, docs)."""
    if _running_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parents[2]


def _data_root() -> Path:
    """Writable application home.

    The portable build keeps every database, log and export beside ``BPI.exe``
    so the whole folder can be copied to a USB stick.  The installed build
    stores user data under ``%LOCALAPPDATA%`` instead of Program Files.
    """
    override = os.environ.get("BPI_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    if _running_frozen():
        executable_dir = Path(sys.executable).resolve().parent
        if (executable_dir / "portable.flag").exists():
            return executable_dir
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "Business Proof Intelligence"
        return executable_dir
    return _bundle_root()


BUNDLE_ROOT = _bundle_root()
PROJECT_ROOT = _data_root()


class Settings(BaseSettings):
    class Config:
        env_prefix = "BPI_"
        env_file = str(PROJECT_ROOT / ".env")
        env_file_encoding = "utf-8"
        extra = "ignore"

    # ------------------------------------------------------------------ app
    app_name: str = "Business Proof Intelligence"
    version: str = "1.0.2"
    host: str = "127.0.0.1"
    port: int = 8722
    debug: bool = False
    cors_origins: list[str] = Field(default_factory=lambda: [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://deskamarx.github.io",
    ])

    # --------------------------------------------------------------- paths
    project_root: Path = PROJECT_ROOT
    storage_dir: Path = PROJECT_ROOT / "storage"
    database_dir: Path = PROJECT_ROOT / "database"
    exports_dir: Path = PROJECT_ROOT / "exports"
    logs_dir: Path = PROJECT_ROOT / "logs"
    backups_dir: Path = PROJECT_ROOT / "backups"
    models_dir: Path = PROJECT_ROOT / "models"
    tools_dir: Path = PROJECT_ROOT / "tools"
    frontend_dist: Path = BUNDLE_ROOT / "frontend" / "dist"

    # ------------------------------------------------------------ ingestion
    max_upload_mb: int = 8192
    max_extracted_gb: float = 160.0
    max_files_per_zip: int = 20000
    max_compression_ratio: float = 250.0
    max_single_file_mb: int = 60
    min_free_gb_after_extract: float = 4.0
    allowed_image_extensions: tuple[str, ...] = (
        ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif",
    )

    # ------------------------------------------------------------ processing
    image_workers: int = 2
    ocr_workers: int = 1
    ocr_engine: str = "paddle"          # paddle | tesseract
    ocr_language: str = "auto"          # auto | en | bn | zh | mixed
    auto_script_detection: bool = True
    ocr_max_side: int = 2000
    ocr_min_confidence: float = 0.35
    paddle_det_model: str = "PP-OCRv5_mobile_det"
    paddle_rec_model_en: str = "en_PP-OCRv5_mobile_rec"
    paddle_rec_model_ch: str = "PP-OCRv5_server_rec"
    tesseract_cmd: str = ""
    tesseract_psm: int = 6
    temp_cleanup_hours: int = 24
    job_stale_minutes: int = 30
    auto_classify: bool = True
    auto_extract: bool = True
    auto_match: bool = True
    auto_start_worker: bool = True

    # --------------------------------------------------------------- limits
    api_page_size_max: int = 200
    excel_max_rows: int = 1_000_000
    phash_distance: int = 6

    # ------------------------------------------------------------- security
    encrypt_secrets: bool = True
    cloud_ai_enabled: bool = False

    # Optional HTTP Basic auth for public/cloud deployments.  When both are
    # set, every request must carry matching credentials (the browser prompts
    # natively).  Empty by default, i.e. trusted local desktop use.
    auth_user: str = ""
    auth_pass: str = ""

    # ------------------------------------------------------------- derived
    @property
    def database_path(self) -> Path:
        return self.database_dir / "bpi.sqlite3"

    @property
    def originals_dir(self) -> Path:
        return self.storage_dir / "originals"

    @property
    def derivatives_dir(self) -> Path:
        return self.storage_dir / "derivatives"

    @property
    def thumbnails_dir(self) -> Path:
        return self.storage_dir / "thumbnails"

    @property
    def temp_dir(self) -> Path:
        return self.storage_dir / "temp"

    @property
    def incoming_dir(self) -> Path:
        return self.storage_dir / "incoming"

    @property
    def resolved_tesseract_cmd(self) -> str:
        if self.tesseract_cmd:
            return self.tesseract_cmd
        for candidate in (
            self.tools_dir / "tesseract" / "tesseract.exe",
            BUNDLE_ROOT / "tools" / "tesseract" / "tesseract.exe",
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        ):
            if candidate.exists():
                return str(candidate)
        return "tesseract"

    def ensure_directories(self) -> None:
        for directory in (
            self.storage_dir, self.originals_dir, self.derivatives_dir,
            self.thumbnails_dir, self.temp_dir, self.incoming_dir,
            self.database_dir, self.exports_dir, self.logs_dir,
            self.backups_dir, self.models_dir, self.tools_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)
        # Paddle model cache lives inside the project so the install is portable.
        os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(self.models_dir / "paddlex"))
        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings


settings = get_settings()
