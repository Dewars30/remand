"""Serve web/dist the way Vercel does with "cleanUrls": true and fetch the share links.

Shared links are /s/<n> and /h/<n> (no .html). Vercel resolves /s/3 to s/3.html and
redirects /s/3.html to /s/3. This runs a small static server with that rule, so the pages
the X intents point at are checked as links, not only as files. Run after the web build.
"""

from __future__ import annotations

import http.client
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "web" / "dist"
VERCEL = json.loads((ROOT / "vercel.json").read_text())


def resolve(path: str) -> tuple[int, Path | str | None]:
    """(status, file | redirect target) for a request path under cleanUrls."""
    rel = path.lstrip("/")
    if VERCEL.get("cleanUrls") and rel.endswith(".html"):
        return 308, "/" + rel.removesuffix(".html")
    for cand in (DIST / rel, DIST / f"{rel}.html", DIST / rel / "index.html"):
        if rel and cand.is_file() and DIST in cand.resolve().parents:
            return 200, cand
    if not rel and (DIST / "index.html").is_file():
        return 200, DIST / "index.html"
    return 404, None


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        status, target = resolve(self.path.split("?")[0])
        if status == 308:
            self.send_response(308)
            self.send_header("Location", str(target))
            self.end_headers()
        elif status == 200 and isinstance(target, Path):
            body = target.read_bytes()
            self.send_response(200)
            self.send_header(
                "Content-Type",
                "text/html; charset=utf-8"
                if target.suffix == ".html"
                else "application/octet-stream",
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args: object) -> None:
        pass


def main() -> int:
    game = json.loads((ROOT / "web/public/traces/game.json").read_text())
    hard = json.loads((ROOT / "web/public/traces/hard.json").read_text())
    expected = {"s": game["scores"]["rounds"], "h": len(hard["cards"])}
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    errors: list[str] = []

    def get(path: str) -> tuple[int, dict[str, str], str]:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("GET", path)
        resp = conn.getresponse()
        body = resp.read().decode("utf-8", "replace")
        headers = {k.lower(): v for k, v in resp.getheaders()}
        conn.close()
        return resp.status, headers, body

    for prefix, total in expected.items():
        for n in range(total + 1):
            status, _, body = get(f"/{prefix}/{n}")
            if status != 200:
                errors.append(f"/{prefix}/{n} -> HTTP {status}")
                continue
            m = re.search(
                r'<meta property="og:image" content="https://[^"/]+(/og/[^"]+\.png)"', body
            )
            if not m or not (DIST / m.group(1).lstrip("/")).is_file():
                errors.append(f"/{prefix}/{n}: og:image missing or not in dist")
            status, headers, _ = get(f"/{prefix}/{n}.html")
            if status != 308 or headers.get("location") != f"/{prefix}/{n}":
                errors.append(f"/{prefix}/{n}.html should redirect to /{prefix}/{n}, got {status}")
    server.shutdown()
    if errors:
        print("clean-URL check failed:\n" + "\n".join(errors))
        return 1
    print(f"clean URLs: ok (/s/0..{expected['s']}, /h/0..{expected['h']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
