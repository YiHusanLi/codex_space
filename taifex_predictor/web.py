from __future__ import annotations

import argparse
import io
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .analysis import analyze
from .data import load_csv_stream

STATIC = Path(__file__).with_name("static")
MAX_BODY = 2 * 1024 * 1024


class DashboardHandler(BaseHTTPRequestHandler):
    def _json(self, status: HTTPStatus, payload: dict[str, object]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler contract
        path = urlparse(self.path).path
        assets = {
            "/": ("index.html", "text/html"),
            "/app.js": ("app.js", "text/javascript"),
            "/style.css": ("style.css", "text/css"),
        }
        if path not in assets:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        filename, content_type = assets[path]
        body = (STATIC / filename).read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler contract
        if urlparse(self.path).path != "/analyze":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY:
                raise ValueError("上傳內容不可為空且不得超過 2 MB")
            payload = json.loads(self.rfile.read(length))
            csv_text = payload.get("csv") if isinstance(payload, dict) else None
            if not isinstance(csv_text, str):
                raise ValueError("請提供 CSV 文字")
            min_train = payload.get("min_train", 120)
            if not isinstance(min_train, int) or isinstance(min_train, bool):
                raise ValueError("min_train 必須是整數")
            threshold = payload.get("confidence_threshold", 0.60)
            if not isinstance(threshold, (int, float)) or isinstance(threshold, bool):
                raise ValueError("confidence_threshold 必須是數字")
            rows = load_csv_stream(io.StringIO(csv_text.lstrip("\ufeff")))
            report = analyze(rows, min_train, confidence_threshold=float(threshold))
            report.pop("prediction_records", None)
            self._json(HTTPStatus.OK, report)
        except (ValueError, json.JSONDecodeError) as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    def log_message(self, format: str, *args: object) -> None:
        return


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="啟動台指分析示範網站")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    print(f"Dashboard: http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
