# Cloud deployment (Render, free tier)

This repository can run as a single free web service: FastAPI + the built React
frontend + Tesseract OCR, all in one container, served under one URL.

## What is in the repo for the cloud

| File | Purpose |
| --- | --- |
| `Dockerfile` | Multi-stage image: builds the React frontend, then a `python:3.12-slim` runtime with `tesseract-ocr` (eng / ben / chi_sim) |
| `render.yaml` | Render Blueprint: free Docker web service, health check on `/api/health`, auto-deploy on push |
| `requirements.cloud.txt` | Backend runtime pins for Linux (no `pywebview` / `pyinstaller` / PaddleOCR) |
| `.dockerignore` | Keeps build context small (no `node_modules`, `tools/`, `models/`, databases) |

## Deploy

1. Push this repository to GitHub.
2. Render dashboard → **New + → Blueprint → connect the repository**.
   Render reads `render.yaml` and creates the service; the first build takes a
   few minutes (npm ci + vite build + pip install).
3. When the build finishes, open the service URL, e.g.
   `https://bpi-xxxx.onrender.com`.

Every subsequent `git push` to `main` redeploys automatically.

## Environment variables

| Key | Default | Meaning |
| --- | --- | --- |
| `BPI_OCR_ENGINE` | `tesseract` (set in `render.yaml`) | OCR engine used by the cloud image |
| `BPI_AUTO_START_WORKER` | `0` | Worker starts on demand from **Processing Centre → Start / resume**, which keeps the free instance within its memory budget |
| `BPI_IMAGE_WORKERS` / `BPI_OCR_WORKERS` | `1` | Concurrency |
| `BPI_AUTH_USER` / `BPI_AUTH_PASS` | unset | When both are set, every request requires HTTP Basic credentials; the browser shows the native login prompt, no frontend changes needed |
| `BPI_CORS_ORIGINS` | `["http://localhost:5173","http://127.0.0.1:5173"]` | JSON list of allowed browser origins. `render.yaml` adds `https://deskamarx.github.io` so the Pages frontend can call the API |

## Connect the GitHub Pages frontend

The Pages site is a static build with no backend. There are two ways to connect
it to a real API:

- **Runtime:** open the Pages URL, enter the backend origin in **Connect a
  running BPI engine** (for example a local engine, tunnel or deployed HTTPS
  URL) and press **Connect**. The value is stored only in that browser.
- **Build time:** add a GitHub Actions **repository variable** named
  `BPI_API_BASE` containing the service URL (for example
  `https://bpi-xxxx.onrender.com`), then re-run **Deploy web frontend to GitHub
  Pages**. The workflow passes it to Vite as `VITE_API_BASE`.

In either case keep the Pages origin in `BPI_CORS_ORIGINS` (for example
`https://deskamarx.github.io`; the backend defaults already include it and
`render.yaml` sets it explicitly). The engine also answers private-network
preflights so a public Pages page can reach a loopback/LAN backend.

Without a reachable backend, the Pages build shows the connection screen with
the Android APK link instead of failing API requests.

## Behaviour of the free instance

- **Ephemeral disk.** The SQLite database and imported evidence live in the
  container filesystem and reset on each redeploy/restart. Use the in-app
  **Backups** page or export the workbook to keep anything.
- **Sleeps after inactivity.** The first request after ~15 minutes of no
  traffic takes ~30-60s to wake the service.
- **Start the OCR worker manually** from the Processing Centre when you import
  evidence.
- Optional: add the Basic-auth secrets above before sharing the link publicly.

## Local image build

```
docker build -t bpi .
docker run --rm -p 8000:8000 -e BPI_AUTH_USER=demo -e BPI_AUTH_PASS=change-me bpi
```

Then open http://localhost:8000.
