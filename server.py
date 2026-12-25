"""Lightweight zero-dependency local server for the Stock Compendium app.

Usage:
    python server.py [port]    # defaults to 8765

Features:
- Serves index.html, charts/, data/, and user_data/ locally.
- Persists user notes, custom stocks, tags, and ratings to user_data/notes.json.
- Saves uploaded/pasted chart images directly to user_data/uploads/<stock_key>/.
- One-click Git commit & push endpoint (/api/git-sync) to keep GitHub updated.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
USER_DATA_DIR = ROOT / "user_data"
UPLOADS_DIR = USER_DATA_DIR / "uploads"
NOTES_FILE = USER_DATA_DIR / "notes.json"

USER_DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
if not NOTES_FILE.exists():
    NOTES_FILE.write_text(json.dumps({"version": 1, "notes": {}, "custom_stocks": []}, indent=2), encoding="utf-8")


def safe_slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s).strip("_")[:80] or "item"


class CompendiumHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            return self._send_json(200, {"ok": True, "mode": "local_server", "repo": str(ROOT)})
        if parsed.path == "/api/notes":
            try:
                data = json.loads(NOTES_FILE.read_text(encoding="utf-8"))
            except Exception:
                data = {"version": 1, "notes": {}, "custom_stocks": []}
            return self._send_json(200, data)
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/notes":
            try:
                data = self._read_json()
                NOTES_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
                return self._send_json(200, {"ok": True, "saved": str(NOTES_FILE)})
            except Exception as exc:
                return self._send_json(400, {"ok": False, "error": str(exc)})

        if parsed.path == "/api/upload":
            try:
                payload = self._read_json()
                stock_key = safe_slug(payload.get("stock_key", "general"))
                filename = safe_slug(payload.get("filename", "image.png"))
                data_url = payload.get("data_url", "")
                if "," not in data_url:
                    return self._send_json(400, {"ok": False, "error": "Invalid data_url"})
                header, b64 = data_url.split(",", 1)
                ext = ".png"
                if "image/jpeg" in header or "image/jpg" in header:
                    ext = ".jpg"
                elif "image/webp" in header:
                    ext = ".webp"
                elif "image/gif" in header:
                    ext = ".gif"
                if not filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")):
                    filename += ext
                ts = int(time.time() * 1000)
                target_dir = UPLOADS_DIR / stock_key
                target_dir.mkdir(parents=True, exist_ok=True)
                out_name = f"{ts}_{filename}"
                out_path = target_dir / out_name
                out_path.write_bytes(base64.b64decode(b64))
                rel_path = f"user_data/uploads/{stock_key}/{out_name}"
                return self._send_json(200, {"ok": True, "path": rel_path})
            except Exception as exc:
                return self._send_json(400, {"ok": False, "error": str(exc)})

        if parsed.path == "/api/delete-upload":
            try:
                payload = self._read_json()
                rel = (payload.get("path") or "").lstrip("/")
                target = (ROOT / rel).resolve()
                if UPLOADS_DIR.resolve() in target.parents and target.exists():
                    target.unlink()
                    return self._send_json(200, {"ok": True})
                return self._send_json(404, {"ok": False, "error": "File not found or outside uploads"})
            except Exception as exc:
                return self._send_json(400, {"ok": False, "error": str(exc)})

        if parsed.path == "/api/git-sync":
            try:
                payload = self._read_json()
                msg = (payload.get("message") or "Update compendium notes and uploaded charts").strip()
                subprocess.run(["git", "add", "user_data/"], cwd=ROOT, check=True, capture_output=True, text=True)
                status = subprocess.run(["git", "status", "--porcelain", "user_data/"], cwd=ROOT, check=True, capture_output=True, text=True)
                if not status.stdout.strip():
                    return self._send_json(200, {"ok": True, "status": "No new changes in user_data/ to commit."})
                subprocess.run(["git", "commit", "-m", msg], cwd=ROOT, check=True, capture_output=True, text=True)
                push = subprocess.run(["git", "push"], cwd=ROOT, capture_output=True, text=True)
                if push.returncode != 0:
                    return self._send_json(500, {"ok": False, "error": push.stderr or push.stdout})
                return self._send_json(200, {"ok": True, "status": "Committed & pushed to GitHub!"})
            except Exception as exc:
                return self._send_json(500, {"ok": False, "error": str(exc)})

        return self._send_json(404, {"ok": False, "error": "Unknown endpoint"})


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    server = ThreadingHTTPServer(("127.0.0.1", port), CompendiumHandler)
    print(f"Stock Compendium server running at http://127.0.0.1:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()


if __name__ == "__main__":
    main()
