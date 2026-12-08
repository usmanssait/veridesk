"""Pure-stdlib local web server and JSON API for the Campus FAQ Agent UI."""

from __future__ import annotations

import json
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .agent import CampusFAQAgent, Citation
from .approval import approve_draft, create_draft, list_drafts, read_published, reject_draft

STATIC_DIR = Path(__file__).resolve().parent / "static"

_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
}


class FAQAppContext:
    """Shared application state injected into the HTTP handler class."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = Path(project_root)
        self.docs_dir = self.project_root / "Doc"
        self.outbox_dir = self.project_root / "outbox"
        self.eval_json_path = self.project_root / "eval" / "evaluation_results.json"
        self.agent = CampusFAQAgent(docs_dir=self.docs_dir, project_root=self.project_root)

    def reload_docs(self) -> int:
        """Reload all Doc/*.md files into a fresh CampusFAQAgent instance."""
        self.agent = CampusFAQAgent(docs_dir=self.docs_dir, project_root=self.project_root)
        return len(self.agent.chunks)


def make_handler(context: FAQAppContext) -> type[BaseHTTPRequestHandler]:
    """Build a request handler bound to a specific FAQAppContext."""

    class FAQRequestHandler(BaseHTTPRequestHandler):
        server_version = "KJSITCampusFAQ/0.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Keep server output concise during tests and demos
            return

        def _send_json(self, status: int, payload: object) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, path: Path) -> None:
            if not path.exists() or not path.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return
            mime = _MIME_TYPES.get(path.suffix.lower(), "application/octet-stream")
            data = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            parsed = json.loads(raw.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("JSON body must be an object.")
            return parsed

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            route = parsed.path

            if route == "/":
                self._send_file(STATIC_DIR / "index.html")
                return
            if route.startswith("/static/"):
                rel = route.removeprefix("/static/")
                safe_path = (STATIC_DIR / rel).resolve()
                if STATIC_DIR.resolve() not in safe_path.parents and safe_path != STATIC_DIR.resolve():
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden"})
                    return
                self._send_file(safe_path)
                return
            if route == "/api/docs":
                doc_files = sorted(
                    p.name for p in context.docs_dir.glob("*.md") if not p.name.startswith("_")
                )
                rules_path = context.docs_dir / "_RULES_FOR_ADDING_DATA.md"
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "docs": doc_files,
                        "chunks": len(context.agent.chunks),
                        "rules_file": "Doc/_RULES_FOR_ADDING_DATA.md" if rules_path.exists() else None,
                    },
                )
                return
            if route == "/api/rules":
                rules_path = context.docs_dir / "_RULES_FOR_ADDING_DATA.md"
                content = rules_path.read_text(encoding="utf-8") if rules_path.exists() else ""
                self._send_json(
                    HTTPStatus.OK,
                    {"filename": "Doc/_RULES_FOR_ADDING_DATA.md", "content": content},
                )
                return
            if route == "/api/drafts":
                drafts = [asdict(d) for d in list_drafts(context.outbox_dir)]
                published = read_published(context.outbox_dir)
                self._send_json(
                    HTTPStatus.OK,
                    {"drafts": drafts, "published_markdown": published},
                )
                return
            if route == "/api/eval":
                if not context.eval_json_path.exists():
                    self._send_json(
                        HTTPStatus.OK,
                        {"summary": None, "results": []},
                    )
                    return
                payload = json.loads(context.eval_json_path.read_text(encoding="utf-8"))
                self._send_json(HTTPStatus.OK, payload)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown route: {route}"})

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            route = parsed.path

            try:
                body = self._read_json_body()
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON: {exc}"})
                return

            if route == "/api/reload":
                chunk_count = context.reload_docs()
                doc_files = sorted(
                    p.name for p in context.docs_dir.glob("*.md") if not p.name.startswith("_")
                )
                self._send_json(
                    HTTPStatus.OK,
                    {"reloaded": True, "docs_count": len(doc_files), "chunks": chunk_count},
                )
                return

            if route == "/api/ask":
                question = str(body.get("question", "")).strip()
                if not question:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Question is required."})
                    return
                resp = context.agent.answer(question)
                self._send_json(HTTPStatus.OK, resp.to_dict())
                return

            if route == "/api/drafts":
                # Re-run or accept structured fields safely through AgentResponse
                question = str(body.get("question", "")).strip()
                if question:
                    resp = context.agent.answer(question)
                else:
                    from .agent import AgentResponse

                    raw_cites = body.get("citations") or []
                    cites = [
                        Citation(
                            doc_file=str(c.get("doc_file", "")),
                            section=str(c.get("section", "")),
                            start_line=int(c.get("start_line", 1)),
                            end_line=int(c.get("end_line", 1)),
                            quote=str(c.get("quote", "")),
                        )
                        for c in raw_cites
                        if isinstance(c, dict)
                    ]
                    raw_pii = body.get("pii_redactions") or []
                    pii_pairs = [
                        (str(p.get("type", "pii")), str(p.get("masked", "***")))
                        for p in raw_pii
                        if isinstance(p, dict)
                    ]
                    resp = AgentResponse(
                        sanitized_query=str(body.get("sanitized_query", "")),
                        answer=str(body.get("answer", "")),
                        refused=bool(body.get("refused", False)),
                        confidence=float(body.get("confidence", 0.0)),
                        refusal_reason=body.get("refusal_reason"),
                        citations=cites,
                        pii_redactions=pii_pairs,
                    )
                draft = create_draft(resp, context.outbox_dir)
                self._send_json(HTTPStatus.CREATED, asdict(draft))
                return

            if route == "/api/drafts/approve":
                draft_id = str(body.get("draft_id", "")).strip()
                reviewer = str(body.get("reviewer", "")).strip()
                note = str(body.get("note", "")).strip()
                try:
                    item = approve_draft(context.outbox_dir, draft_id, reviewer, note)
                except (ValueError, KeyError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, asdict(item))
                return

            if route == "/api/drafts/reject":
                draft_id = str(body.get("draft_id", "")).strip()
                reviewer = str(body.get("reviewer", "")).strip()
                reason = str(body.get("reason", "")).strip()
                try:
                    item = reject_draft(context.outbox_dir, draft_id, reviewer, reason)
                except (ValueError, KeyError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, asdict(item))
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown route: {route}"})

    return FAQRequestHandler


def create_server(
    project_root: Path, host: str = "127.0.0.1", port: int = 8000
) -> ThreadingHTTPServer:
    """Create a configured ThreadingHTTPServer without starting the forever loop."""
    context = FAQAppContext(project_root)
    handler_cls = make_handler(context)
    return ThreadingHTTPServer((host, port), handler_cls)


def serve_web(project_root: Path, host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the local Campus FAQ Agent web UI."""
    server = create_server(project_root, host=host, port=port)
    print(f"KJSIT Campus FAQ Agent Web UI running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
    finally:
        server.server_close()
