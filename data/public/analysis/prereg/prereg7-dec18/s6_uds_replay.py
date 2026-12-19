"""Independent offline end-to-end replay of Part 7 seam S6 (Uvicorn/Starlette UDS).

Reproduces the recorded S6 observation using a real Unix-domain-socket HTTP/1.0
request served by Uvicorn (`h11`) into a Starlette route handler:
- encode/starlette @ 0fad45dd4cb5d13e34aee2b58d5f8fbd72e3c64d (starlette/datastructures.py)
- encode/uvicorn   @ 843ead870188fc32e355b8e802c060bbfbdaac0f (uvicorn/protocols/utils.py)

Building the image downloads packages and two pinned Git revisions.
The replay runs offline and needs no provider key.
  docker build -f data/public/analysis/prereg/prereg7-dec18/Dockerfile.s6 -t remand-s6 .
  docker run --rm -i --network=none --read-only \\
    --tmpfs /tmp:rw,noexec,nosuid,size=64m --memory=512m --cpus=1 \\
    --pids-limit=64 -e PYTHONDONTWRITEBYTECODE=1 \\
    remand-s6 python - < data/public/analysis/prereg/prereg7-dec18/s6_uds_replay.py
"""

import json
import socket
import threading
import time

import uvicorn
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route


async def show(request):
    return JSONResponse({"url": str(request.url), "scope_server": request.scope.get("server")})


socket_path = "/tmp/remand-uds.sock"
server = uvicorn.Server(
    uvicorn.Config(
        Starlette(routes=[Route("/inspect", show)]),
        uds=socket_path,
        http="h11",
        lifespan="off",
        log_level="critical",
    )
)
thread = threading.Thread(target=server.run, daemon=True)
thread.start()
try:
    deadline = time.monotonic() + 5
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.04)
    assert server.started
    for label, headers, expected in (
        ("HTTP/1.0 no Host", b"", "http:///tmp/remand-uds.sock:None/inspect"),
        ("HTTP/1.0 with Host", b"Host: example.test\r\n", "http://example.test/inspect"),
    ):
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(3)
            conn.connect(socket_path)
            conn.sendall(b"GET /inspect HTTP/1.0\r\nConnection: close\r\n" + headers + b"\r\n")
            chunks = []
            while chunk := conn.recv(8192):
                chunks.append(chunk)
        head, body = b"".join(chunks).split(b"\r\n\r\n", 1)
        result = json.loads(body)
        assert head.startswith(b"HTTP/1.1 200 OK")
        assert result["scope_server"] == [socket_path, None]
        assert result["url"] == expected
        print(json.dumps({"case": label, "status": head.splitlines()[0].decode(), **result}))
finally:
    server.should_exit = True
    thread.join(timeout=3)
