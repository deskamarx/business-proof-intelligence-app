"""Deploy Business Proof Intelligence to Modal (free Starter plan).

Modal's Starter plan includes $30/month of compute and needs no credit card.
This file builds one Debian image with Tesseract (eng / ben / chi_sim), the
built React frontend and the FastAPI backend, then exposes the whole app as a
single public HTTPS endpoint.

Deploy from the repository root::

    pip install modal
    modal setup                 # one-time browser login
    modal deploy deploy/modal_app.py

Optional HTTP Basic auth (recommended for a public demo)::

    $env:BPI_AUTH_USER = "demo"
    $env:BPI_AUTH_PASS = "change-me"
    modal deploy deploy/modal_app.py

The app keeps its SQLite database and uploaded evidence on the container's
local disk.  Modal containers are ephemeral, so demo data resets whenever the
container is replaced (redeploy or cold start).  Export the workbook or use the
Backups page before that happens.
"""
from __future__ import annotations

import os

import modal

APP_NAME = "bpi"
DATA_DIR = "/tmp/bpi-data"

# Everything that is generated locally or Windows-only.  Keeping this list
# tight matters: Modal uploads the remaining files on every deploy.
IGNORE = [
    ".git",
    ".git/**",
    ".buildvenv/**",
    ".pytest_cache/**",
    "**/__pycache__/**",
    "**/*.pyc",
    "frontend/node_modules/**",
    "frontend/dist/**",
    "build/**",
    "release/**",
    "dist_installer/**",
    "tools/**",
    "models/**",
    "database/**",
    "storage/**",
    "logs/**",
    "exports/**",
    "backups/**",
    "tests/**",
    "**/*.zip",
]

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install(
        "curl",
        "libgl1",
        "libglib2.0-0",
        "nodejs",
        "npm",
        "tesseract-ocr",
        "tesseract-ocr-ben",
        "tesseract-ocr-chi-sim",
        "tesseract-ocr-eng",
        "tesseract-ocr-osd",
    )
    # copy=True is required: the next build steps need the source in the image.
    .add_local_dir(".", remote_path="/app", ignore=IGNORE, copy=True)
    .run_commands(
        "cd /app/frontend && npm ci && npm run build",
        "pip install --no-cache-dir -r /app/requirements.cloud.txt",
    )
    .env(
        {
            "BPI_DATA_DIR": DATA_DIR,
            "BPI_OCR_ENGINE": "tesseract",
            "BPI_AUTO_START_WORKER": "1",
            "BPI_IMAGE_WORKERS": "1",
            "BPI_OCR_WORKERS": "1",
            "PYTHONPATH": "/app/backend",
            "PYTHONUNBUFFERED": "1",
        }
    )
)

app = modal.App(APP_NAME, image=image)

# Optional Basic-auth secret, created inline from the deployer's environment so
# there is no extra `modal secret create` step.
_optional_env: dict[str, str] = {}
if os.environ.get("BPI_AUTH_USER") and os.environ.get("BPI_AUTH_PASS"):
    _optional_env["BPI_AUTH_USER"] = os.environ["BPI_AUTH_USER"]
    _optional_env["BPI_AUTH_PASS"] = os.environ["BPI_AUTH_PASS"]
if os.environ.get("BPI_CORS_ORIGINS"):
    _optional_env["BPI_CORS_ORIGINS"] = os.environ["BPI_CORS_ORIGINS"]
_secrets = [modal.Secret.from_dict(_optional_env)] if _optional_env else []

# 1 warm container keeps the in-process OCR worker alive and avoids cold starts.
# It costs roughly $7/month at 0.125 CPU / 512 MiB, inside the $30 free credit.
# Set BPI_MIN_CONTAINERS=0 to pay only when requests arrive (jobs may pause).
_min_containers = int(os.environ.get("BPI_MIN_CONTAINERS", "1"))


@app.function(
    image=image,
    secrets=_secrets,
    min_containers=_min_containers,
    max_containers=1,  # one writer for the SQLite database
    timeout=900,
)
@modal.concurrent(max_inputs=20)
@modal.asgi_app()
def web():
    import sys

    sys.path.insert(0, "/app/backend")
    from app.main import app as fastapi_app

    return fastapi_app
