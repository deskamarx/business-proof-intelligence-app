# Changelog

## 1.0.1 (2026-12-20)
- Fixed GitHub Pages project-subpath routing (`BrowserRouter` basename) and added a static-preview fallback when no backend is reachable.
- Added `VITE_API_BASE` support for split frontend/API deployments and cleaned up API error messages.
- Made Android build configuration portable (no machine-specific Python or aapt2 paths in tracked files).
- Surface Android backend startup errors immediately instead of waiting for timeout.
- Added a default GitHub-hosted `update.json` manifest for in-app updates.
- Updated release docs, Pages workflow actions, and Render/Modal CORS configuration.

## 1.0.0 (2026-11-30)
- Initial release: FastAPI/SQLite backend, React/TS frontend.
- CPU OCR for English/Bengali/Chinese.
- ZIP evidence ingestion, duplicate detection, resumable jobs.
- Structured extraction, verification workbench, reconciliation.
- 19-sheet Excel export (17 required + extras).
- Windows installer/launcher scripts, tests (37 passing).
