"""A local HTTP server that serves the JSON fixtures, so the fetch tool does real HTTP."""

import threading
from collections.abc import Generator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import override


def _handler_for(root: Path) -> type[BaseHTTPRequestHandler]:
    resolved_root = root.resolve()

    class FixtureHandler(BaseHTTPRequestHandler):
        @override
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            relative = self.path.split("?", 1)[0].strip("/")
            target = (resolved_root / f"{relative}.json").resolve()
            if not target.is_relative_to(resolved_root) or not target.is_file():
                self._send(404, b'{"error": "not found"}')
                return
            self._send(200, target.read_bytes())

        def _send(self, status: int, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return FixtureHandler


@contextmanager
def serve_fixtures(root: Path, host: str = "127.0.0.1", port: int = 0) -> Generator[str]:
    """Serve `root/<path>.json` at `/<path>` and yield the base URL. Port 0 picks a free one."""
    server = ThreadingHTTPServer((host, port), _handler_for(root))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://{host}:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
