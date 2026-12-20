# Business Proof Intelligence (BPI)

Local-first application for turning business evidence (invoices, receipts, chat
screenshots, bank slips, IMEI photos) into structured, verified, reconciled and
auditable records. Every record is traceable to a permanent Proof ID.

**Android APK:** [Download BPI-android-release.apk](https://github.com/deskamarx/business-proof-intelligence-app/releases/latest/download/BPI-android-release.apk) _(signed, offline OCR)_
**Web frontend:** https://deskamarx.github.io/business-proof-intelligence-app/ _(static UI; run/deploy the backend for full functionality)_
**Source:** https://github.com/deskamarx/business-proof-intelligence-app

## Android app (offline)

The signed release APK runs the complete backend on-device via Chaquopy
(FastAPI + SQLite + Pillow) and uses Tesseract through a native Java bridge
(`eng`, `ben`, `chi_sim` language data bundled). No remote AI calls are made by
default.

- Download: [BPI-android-release.apk](https://github.com/deskamarx/business-proof-intelligence-app/releases/latest/download/BPI-android-release.apk)
- Install: `adb install BPI-android-release.apk` (Android 7.0+, arm64-v8a / x86_64)
- SHA-256: `af1d7531fd6844d7f1779551b3c79fc5a9e34b643e8a872317e39711345302b9`
- In-app updates: see [`docs/ANDROID-UPDATES.md`](docs/ANDROID-UPDATES.md)

## Quick start (Windows 11, no admin)

1. Extract the release ZIP.
2. Run `scripts\install_bpi.ps1` once (creates `.venv`, installs dependencies).
3. Run `scripts\start_bpi.bat` (starts server on http://127.0.0.1:8730 and opens browser).

## Run from source

```
# backend
set PYTHONPATH=backend
python -m uvicorn app.main:app --port 8730

# frontend (dev, proxies /api to :8730)
cd frontend && npm install && npm run dev
```

## Tests

```
set PYTHONPATH=backend
python -m pytest -q
```

37 tests (18 acceptance + 19 unit). Real OCR tests use the bundled engines.

## Cloud deployment (free, no card)

The recommended host is **Modal** ($30/month free compute, custom Debian image,
no credit card). It runs FastAPI, the built React frontend and Tesseract OCR
(eng / ben / chi_sim) behind one public HTTPS URL:

```powershell
python -m pip install --upgrade modal
modal setup
modal deploy deploy/modal_app.py
```

Optional Basic auth: set `BPI_AUTH_USER` and `BPI_AUTH_PASS` before deploying.
See [`docs/MODAL-DEPLOY.md`](docs/MODAL-DEPLOY.md) for cost, data and operations.

A Render Blueprint (`render.yaml`) and a plain `Dockerfile` are also included
for hosts that support Docker; the earlier Render free instance is currently
unreachable, which is why Modal is the recommended path.

Notes: cloud containers use ephemeral disk, so imported demo data resets on
redeploy; the OCR worker starts on demand from the Processing Centre.

## Features

- 27 normalised SQLite tables, foreign keys, indexes
- Proof IDs `PRF-000001` ... with many-to-many evidence links
- CPU OCR: English/Chinese/Bengali (Tesseract 5.4 bundled on Windows;
  PaddleOCR optional on Windows, Tesseract in the cloud image)
- ZIP ingestion with traversal/bomb protection, SHA-256 + perceptual duplicates
- Structured extraction, conservative record creation, verification workbench
- Reconciliation proposals (never auto-approved)
- 17 required Excel sheets (+ Product Catalogue + Audit Trail = 19 tabs)
- Backups, audit logs, global search, dashboard

## Limitations

- OCR accuracy depends on image quality and language; low-confidence results are
  flagged for human verification rather than auto-corrected.
- Cloud AI is disabled by default and requires explicit consent.
