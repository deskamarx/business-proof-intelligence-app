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
- SHA-256: `2036b12ef86cb556bbe24fea6a3bc4b3592f752394b75e5953f51b6da572503f`
- In-app updates: see [`docs/ANDROID-UPDATES.md`](docs/ANDROID-UPDATES.md)

## Web frontend (GitHub Pages)

The Pages deployment is the React interface only. It has no Python backend, so
when no API answers it shows a **Connect a running BPI engine** screen instead
of broken API calls. Enter the URL of a local or deployed backend there (saved
per browser) to use the Pages site without rebuilding.

You can also bake the backend origin into the Pages build:

1. Deploy the backend (Docker, Render or Modal) and confirm `/api/health` works.
2. In GitHub → **Settings → Secrets and variables → Actions → Variables**, add
   `BPI_API_BASE` with the backend origin, for example `https://bpi.onrender.com`.
3. Allow the Pages origin in the backend's CORS settings; the built-in defaults
   already include `https://deskamarx.github.io`, and `BPI_CORS_ORIGINS` can be
   set explicitly for other hosts (already set in `render.yaml`).
4. Re-run the **Deploy web frontend to GitHub Pages** workflow.

No backend host is currently provisioned from this repository's build
environment; until one is deployed or connected at runtime, the Pages URL shows
the connection screen.

The Pages workflow builds with the repository base path and publishes
`frontend/dist` to the `gh-pages` branch, including a `404.html` fallback for
deep links.

## Quick start (Windows 11, no admin)

1. Extract the release ZIP.
2. Run `scripts\install_bpi.ps1` once (creates `.venv`, installs dependencies).
3. Run `scripts\start_bpi.bat` (starts server on http://127.0.0.1:8730 and opens browser).

## Run from source

```
# backend
set PYTHONPATH=backend
python -m uvicorn app.main:app --port 8722

# frontend (dev, proxies /api to :8722)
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
