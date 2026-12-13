"""Check the built share pages and their preview images (run after the web build).

- dist/s/<n>.html exists for every possible score, names that score in og:title,
  points og:image / twitter:image at /og/score-<n>.png and sends people to /?s=<n>
- every image is a 1200x630 PNG, byte-identical to web/share/og/ and to the sha256
  recorded when it was rendered, and was rendered from the scores in game.json
- the landing page's preview is the spoiler-free landing image and names no score
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "web" / "dist"
SHARE = ROOT / "web" / "share" / "og"
GAME = ROOT / "web" / "public" / "traces" / "game.json"
HARD = ROOT / "web" / "public" / "traces" / "hard.json"
SITE_URL = "https://remand-theta.vercel.app"


def meta(html: str, key: str) -> str | None:
    m = re.search(rf'<meta (?:property|name)="{re.escape(key)}" content="([^"]*)"', html)
    return m.group(1) if m else None


def png_size(data: bytes) -> tuple[int, int]:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def check() -> list[str]:
    errors: list[str] = []
    game = json.loads(GAME.read_text())
    total = game["scores"]["rounds"]
    manifest = json.loads((SHARE / "manifest.json").read_text())
    rounds = [
        [r["case_id"], r["remand"], r["grep_agent"], r["ground_truth"]] for r in game["rounds"]
    ]
    if manifest["scores"] != game["scores"] or manifest["rounds"] != rounds:
        errors.append("share images were rendered from other scores: run make share-images")
    hard = json.loads(HARD.read_text())
    hard_total = len(hard["cards"])
    if manifest.get("hard_scores") != hard["scores"]:
        errors.append("hard-mode images were rendered from other scores: run make share-images")

    def image(name: str) -> None:
        built = DIST / "og" / f"{name}.png"
        if not built.exists():
            errors.append(f"dist/og/{name}.png missing")
            return
        data = built.read_bytes()
        if png_size(data) != (1200, 630):
            errors.append(f"dist/og/{name}.png is {png_size(data)}, want 1200x630")
        if data != (SHARE / f"{name}.png").read_bytes():
            errors.append(f"dist/og/{name}.png differs from web/share/og/{name}.png")
        if hashlib.sha256(data).hexdigest() != manifest["images"].get(name):
            errors.append(f"{name}.png does not match its rendered sha256: run make share-images")

    for n in range(total + 1):
        page = DIST / "s" / f"{n}.html"
        if not page.exists():
            errors.append(f"dist/s/{n}.html missing")
            continue
        html = page.read_text()
        want = f"{SITE_URL}/og/score-{n}.png"
        for key in ("og:image", "twitter:image"):
            if meta(html, key) != want:
                errors.append(f"s/{n}.html {key} = {meta(html, key)!r}, want {want!r}")
        if f"{n}/{total}" not in (meta(html, "og:title") or ""):
            errors.append(f"s/{n}.html og:title does not name {n}/{total}")
        if f"url=/?s={n}" not in html or f'location.replace("/?s={n}")' not in html:
            errors.append(f"s/{n}.html does not send people to /?s={n}")
        image(f"score-{n}")

    for n in range(hard_total + 1):
        page = DIST / "h" / f"{n}.html"
        if not page.exists():
            errors.append(f"dist/h/{n}.html missing")
            continue
        html = page.read_text()
        want = f"{SITE_URL}/og/hard-score-{n}.png"
        for key in ("og:image", "twitter:image"):
            if meta(html, key) != want:
                errors.append(f"h/{n}.html {key} = {meta(html, key)!r}, want {want!r}")
        if f"{n}/{hard_total}" not in (meta(html, "og:title") or ""):
            errors.append(f"h/{n}.html og:title does not name {n}/{hard_total}")
        if f"url=/?h={n}#/hard" not in html or f'location.replace("/?h={n}#/hard")' not in html:
            errors.append(f"h/{n}.html does not send people to the hard deck with ?h={n}")
        image(f"hard-score-{n}")

    index = (DIST / "index.html").read_text()
    if meta(index, "og:image") != f"{SITE_URL}/og/landing.png":
        errors.append("index.html og:image is not the landing image")
    if re.search(r"\d", meta(index, "og:description") or "x"):
        errors.append("index.html og:description names a number (keep the landing spoiler-free)")
    image("landing")
    return errors


if __name__ == "__main__":
    problems = check()
    for problem in problems:
        print(f"share-pages: {problem}", file=sys.stderr)
    if problems:
        sys.exit(1)
    print("share pages: ok")
