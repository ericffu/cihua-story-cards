#!/usr/bin/env python3
"""Dependency-free local HTTP server for the 词话 workspace."""

from __future__ import annotations

import argparse
import json
import mimetypes
import threading
import uuid
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from cihua_core import (
    ASSET_DIR,
    CihuaError,
    data_dir,
    delete_card,
    generation_backend_name,
    generate_and_attach_image,
    get_card,
    image_generation_capability,
    list_cards,
    parse_words,
    random_vocabulary,
    run_agent_generation,
    save_card,
    seed_demo_cards,
    stats,
    vocabulary_sources,
)


STATIC_DIR = ASSET_DIR / "dashboard"
JOBS: dict[str, dict[str, object]] = {}
JOBS_LOCK = threading.Lock()


def update_job(job_id: str, **changes: object) -> None:
    with JOBS_LOCK:
        JOBS[job_id].update(changes)


def generation_worker(job_id: str, words: list[str], language_code: str, image_requested: bool) -> None:
    update_job(job_id, status="running", phase="story")
    try:
        generated = run_agent_generation(words, language_code)
        saved = save_card(generated, source=f"web-{generation_backend_name()}")
        image_status = "not-requested"
        image_error = ""
        if image_requested:
            capability = image_generation_capability()
            if capability["available"]:
                update_job(job_id, phase="image", card=saved, image_status="generating")
                try:
                    saved = generate_and_attach_image(saved)
                    image_status = "complete"
                except Exception as image_exc:  # The text card remains useful if image generation fails.
                    image_status = "failed"
                    image_error = str(image_exc) if isinstance(image_exc, CihuaError) else "配图生成失败，已使用默认插画。"
            else:
                image_status = "unavailable"
                image_error = str(capability["reason"])
        update_job(
            job_id,
            status="complete",
            phase="complete",
            card=saved,
            image_requested=image_requested,
            image_status=image_status,
            image_error=image_error,
        )
    except Exception as exc:  # Keep the background worker from dying silently.
        message = str(exc) if isinstance(exc, CihuaError) else "生成过程中发生意外错误，请重试。"
        update_job(job_id, status="failed", error=message)


class CihuaHandler(BaseHTTPRequestHandler):
    server_version = "Cihua/0.1"

    def log_message(self, format: str, *args: object) -> None:
        return

    def send_json(self, payload: object, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path: Path) -> None:
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        body = path.read_bytes()
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict[str, object]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise CihuaError("请求长度无效。") from exc
        if length <= 0 or length > 1_000_000:
            raise CihuaError("请求内容为空或过大。")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CihuaError("请求不是有效 JSON。") from exc
        if not isinstance(payload, dict):
            raise CihuaError("请求必须是 JSON 对象。")
        return payload

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        try:
            if path == "/api/health":
                self.send_json({"status": "ok", "brand": "词话"})
                return
            if path == "/api/capabilities":
                self.send_json({
                    "story_generation": {"available": generation_backend_name() != "unconfigured", "backend": generation_backend_name()},
                    "image_generation": image_generation_capability(),
                })
                return
            if path == "/api/cards":
                language = query.get("language_code", [None])[0]
                self.send_json({"cards": list_cards(language)})
                return
            if path.startswith("/api/cards/"):
                self.send_json({"card": get_card(path.rsplit("/", 1)[-1])})
                return
            if path == "/api/stats":
                self.send_json(stats())
                return
            if path == "/api/vocabulary/sources":
                self.send_json({"sources": vocabulary_sources()})
                return
            if path == "/api/vocabulary/random":
                exam_code = str(query.get("bank_code", query.get("exam_code", ["cet4"]))[0])
                try:
                    count = int(query.get("count", ["5"])[0])
                except ValueError as exc:
                    raise CihuaError("随机词数必须是整数。") from exc
                words = random_vocabulary(exam_code, count)
                self.send_json({
                    "bank_code": exam_code,
                    "exam_code": exam_code,
                    "count": len(words),
                    "words": words,
                })
                return
            if path.startswith("/api/generations/"):
                job_id = path.rsplit("/", 1)[-1]
                with JOBS_LOCK:
                    job = JOBS.get(job_id)
                    snapshot = dict(job) if job else None
                if snapshot is None:
                    self.send_json({"error": "没有找到这个生成任务。"}, HTTPStatus.NOT_FOUND)
                else:
                    self.send_json(snapshot)
                return
            if path.startswith("/media/"):
                filename = Path(path).name
                self.send_file(data_dir() / "images" / filename)
                return
            if path == "/":
                self.send_file(STATIC_DIR / "index.html")
                return
            static_path = (STATIC_DIR / path.lstrip("/")).resolve()
            if STATIC_DIR.resolve() not in static_path.parents:
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            self.send_file(static_path)
        except CihuaError as exc:
            self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/generations":
                payload = self.read_json()
                words = parse_words(payload.get("words", []))
                language_code = str(payload.get("language_code", "en"))
                if language_code not in {"en", "es"}:
                    raise CihuaError("仅支持英语和西班牙语。")
                image_requested = bool(payload.get("image_requested", False))
                job_id = str(uuid.uuid4())
                with JOBS_LOCK:
                    JOBS[job_id] = {
                        "id": job_id,
                        "status": "queued",
                        "phase": "queued",
                        "language_code": language_code,
                        "words": words,
                    }
                threading.Thread(
                    target=generation_worker,
                    args=(job_id, words, language_code, image_requested),
                    daemon=True,
                ).start()
                self.send_json({"id": job_id, "status": "queued"}, HTTPStatus.ACCEPTED)
                return
            if parsed.path == "/api/seed-demo":
                self.send_json({"cards": seed_demo_cards()}, HTTPStatus.CREATED)
                return
            self.send_error(HTTPStatus.NOT_FOUND)
        except CihuaError as exc:
            self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path.startswith("/api/cards/"):
                card_id = parsed.path.rsplit("/", 1)[-1]
                self.send_json({"deleted": delete_card(card_id)})
                return
            self.send_error(HTTPStatus.NOT_FOUND)
        except CihuaError as exc:
            self.send_json({"error": str(exc)}, HTTPStatus.NOT_FOUND)


def main() -> None:
    parser = argparse.ArgumentParser(description="启动词话本地工作台")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", dest="open_browser")
    parser.add_argument("--seed-demo", action="store_true")
    args = parser.parse_args()

    if args.seed_demo:
        seed_demo_cards()
    server = ThreadingHTTPServer((args.host, args.port), CihuaHandler)
    url = f"http://{args.host}:{args.port}"
    print(f"词话工作台已启动：{url}", flush=True)
    if args.open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
