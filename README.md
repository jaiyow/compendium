# 📈 Stock Compendium (US + India Model Book)

An interactive, GitHub-maintained trading compendium combining:
- **🇺🇸 US Catalyst Compendium (150 Setups, 1999–2026)**: High-impact earnings beats, biotech catalysts, and PR/story episodic pivots with ±4W daily OHLCV candlestick charts, 9/21/50 EMA, volume, pinpointed Trigger Bar (`T0`), and verified catalyst news.
- **🇮🇳 India Stage 2 Leaders Compendium (Top 100 Stocks, 2026)**: Curated from TheWrap India scanners (`Stage 2 leaders`, `New 52-week high today`, and `New all-time high`), ranked by multi-scan confluence, Relative Strength (RS), 1Y momentum, and fundamental earnings/sales growth — with algorithmically pinpointed Stage 2 Move Start (`T0`) charts and verified corporate catalysts/events around the move start date.

## ✨ Interactive Features
- **US & IN Market Tabs** with dedicated KPI ribbons, scan/category filters, sorting, Card Grid view, and Table view.
- **Personal Notes & Trade Journal per Stock**: Add markdown/plain notes, setup tags (e.g., `EP`, `VCP`, `HTF`, `A+`, `Watchlist`), star ratings, and custom stocks.
- **Image Uploads per Stock**: Upload multiple chart markups/screenshots (click, drag-and-drop, or `Ctrl+V` clipboard paste directly into any stock's modal) with lightbox zoom and captions.
- **3 Seamless Persistence Modes**:
  1. **Browser IndexedDB (Zero Setup)**: Works instantly offline and on GitHub Pages with generous storage for notes and high-res screenshots.
  2. **Direct GitHub Repo Sync (From GitHub Pages!)**: Click **☁️ GitHub Sync** in the top bar, enter a Fine-Grained GitHub Personal Access Token (`Contents: Read & Write` on `jaiyow/compendium`, stored only in your browser), and push/pull `user_data/notes.json` + `user_data/uploads/` straight to this GitHub repository from any browser or device.
  3. **Local Server Mode (`python server.py`)**: Run locally to write notes and uploaded images directly to disk under `user_data/` with one-click Git commit & push.
- **JSON Export / Import Backup**: Full portable backup including embedded images.

## 🚀 Quick Start (Local)
```bash
git clone https://github.com/jaiyow/compendium.git
cd compendium
python server.py
# Open http://127.0.0.1:8765
```

## 🌐 Live Site (GitHub Pages)
https://jaiyow.github.io/compendium/

## 📁 Repository Layout
- `index.html` — Single-file interactive web app (loads `data/us_events.json`, `data/in_events.json`, and `user_data/notes.json`)
- `server.py` — Optional zero-dependency local Python server for disk storage & Git push
- `data/` — Normalized US (`us_events.json`) and India (`in_events.json`) datasets + Indian OHLCV windows
- `charts/us/` & `charts/in/` — Dark-mode ±4W daily candlestick + volume + 9/21/50 EMA charts
- `user_data/notes.json` & `user_data/uploads/` — Your persisted notes, custom stocks, and uploaded images
- `scripts/` — Reproducible Python pipeline for India scan scoring, OHLCV fetching, T0 pinpointing, catalyst enrichment, and chart rendering
