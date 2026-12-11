"""L2_POLICY_V2: full-history governance layer, for new `_l2v2` missions only.

For a repo, L2 holds every issue and PR (title, body, comments and review comments) and every
commit message created strictly before the mission's governance cutoff. Items are in
chronological order, de-duplicated by SHA-256, and have no item cap.

- Anything referencing the task's own upstream fix PR is excluded: the PR itself, any
  thread, comment or commit that mentions it.
- Only comments and review comments dated before the cutoff are kept. Current state, labels
  and merge status are not rendered, because they can reflect events after the cutoff.
- If the whole bundle would exceed `MAX_BUNDLE_TOKENS`, the oldest L2 items are dropped
  first, and the number dropped is recorded.

GitHub pages are fetched with `gh api`, page by page, cached under data/raw/github_cache, and
paced against the core rate limit. The frozen E1–E5 bundles never use this policy.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from remand.bundle.compiler import count_tokens, get_encoder
from remand.config import RAW_DATA_DIR

POLICY_ID = "L2_POLICY_V2"
MAX_BUNDLE_TOKENS = 3_500_000
CACHE_DIR = RAW_DATA_DIR / "github_cache"
RECORD_OVERHEAD_TOKENS = 40  # <RECORD id=… layer=… path=… ts=…> wrapper, measured upper bound
_MIN_REMAINING = 200


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


class GhPager:
    """`gh api` GET with a per-URL disk cache and rate-limit pacing."""

    def __init__(self, repo: str, log: Any = print) -> None:
        self.dir = CACHE_DIR / repo.replace("/", "__")
        self.dir.mkdir(parents=True, exist_ok=True)
        self.log = log
        self.live_calls = 0

    def _path(self, url: str) -> Path:
        return self.dir / f"{hashlib.sha256(url.encode()).hexdigest()[:24]}.json"

    def _pace(self) -> None:
        if self.live_calls % 50:
            return
        proc = subprocess.run(
            ["gh", "api", "rate_limit", "--jq", ".resources.core"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            return
        core = json.loads(proc.stdout)
        if core["remaining"] < _MIN_REMAINING:
            wait = max(0, core["reset"] - int(time.time())) + 5
            self.log(f"[l2v2] rate limit low ({core['remaining']}); sleeping {wait}s")
            time.sleep(wait)

    def get(self, url: str) -> list[dict[str, Any]]:
        path = self._path(url)
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))["data"]
        for attempt in range(6):
            self._pace()
            proc = subprocess.run(["gh", "api", url], capture_output=True, text=True, check=False)
            self.live_calls += 1
            if proc.returncode == 0:
                data = json.loads(proc.stdout or "[]")
                path.write_text(json.dumps({"url": url, "data": data}), encoding="utf-8")
                return data
            wait = min(300, 5 * 2**attempt)
            self.log(f"[l2v2] gh api failed ({proc.stderr.strip()[:120]}); retry in {wait}s")
            time.sleep(wait)
        raise RuntimeError(f"gh api failed repeatedly: {url}")

    def created_before(self, endpoint: str, cutoff: datetime) -> list[dict[str, Any]]:
        """Page an ascending-by-creation list endpoint until items reach the cutoff."""
        out: list[dict[str, Any]] = []
        page = 1
        while True:
            sep = "&" if "?" in endpoint else "?"
            batch = self.get(f"{endpoint}{sep}sort=created&direction=asc&per_page=100&page={page}")
            if not batch:
                return out
            for obj in batch:
                if _parse(obj["created_at"]) >= cutoff:
                    return out
                out.append(obj)
            if page % 20 == 0:
                self.log(f"[l2v2] {endpoint}: {len(out)} items through page {page}")
            page += 1


def _ref_pattern(repo: str, pr_number: int) -> re.Pattern[str]:
    return re.compile(
        rf"(#{pr_number}\b|{re.escape(repo)}/(pull|issues)/{pr_number}\b|"
        rf"/pull/{pr_number}\b|/issues/{pr_number}\b|GH-{pr_number}\b)",
        re.I,
    )


def _render_thread(
    issue: dict[str, Any], comments: list[dict[str, Any]], reviews: list[dict[str, Any]]
) -> str:
    kind = "PR" if "pull_request" in issue else "ISSUE"
    user = (issue.get("user") or {}).get("login", "unknown")
    parts = [
        f"{kind} #{issue['number']} (created={issue['created_at']}) by @{user}",
        f"Title: {issue.get('title') or ''}",
        "",
        (issue.get("body") or "").strip(),
    ]
    events = [("comment", c) for c in comments] + [("review comment", r) for r in reviews]
    events.sort(key=lambda e: e[1]["created_at"])
    for label, c in events:
        who = (c.get("user") or {}).get("login", "unknown")
        where = f" on {c['path']}" if label == "review comment" and c.get("path") else ""
        parts.append(f"\n--- {label} by @{who} at {c['created_at']}{where} ---")
        parts.append((c.get("body") or "").strip())
    return "\n".join(parts).strip()


def _commit_items(repo_dir: Path, base_commit: str, cutoff: datetime) -> list[dict[str, str]]:
    proc = subprocess.run(
        [
            "git",
            "-C",
            str(repo_dir),
            "log",
            base_commit,
            "--date=iso-strict",
            "--format=COMMIT_START%n%H%n%cI%n%an%n%B%nCOMMIT_END",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    items = []
    for blk in proc.stdout.split("COMMIT_START\n")[1:]:
        lines = blk.split("\nCOMMIT_END")[0].splitlines()
        if len(lines) < 3:
            continue
        sha, cdate, author = lines[0], lines[1], lines[2]
        if _parse(cdate) >= cutoff:
            continue
        msg = "\n".join(lines[3:]).strip()
        items.append(
            {
                "source_path": f"git/commit/{sha[:12]}",
                "timestamp_or_turn": _parse(cdate).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "text": f"Commit {sha[:12]} ({cdate}) by {author}\n{msg}",
            }
        )
    return items


def collect_l2_policy_v2(
    repo: str,
    cutoff_iso: str,
    *,
    repo_dir: Path,
    base_commit: str,
    exclude_pr: int,
    log: Any = print,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Return (L2 items oldest first, stats). Items are not yet fitted to the token budget."""
    cutoff = _parse(cutoff_iso)
    ref = _ref_pattern(repo, exclude_pr)
    gh = GhPager(repo, log)

    issues = gh.created_before(f"repos/{repo}/issues?state=all", cutoff)
    comments = gh.created_before(f"repos/{repo}/issues/comments", cutoff)
    reviews = gh.created_before(f"repos/{repo}/pulls/comments", cutoff)

    by_issue: dict[int, list[dict[str, Any]]] = {}
    for c in comments:
        num = int(c["issue_url"].rsplit("/", 1)[1])
        by_issue.setdefault(num, []).append(c)
    by_pr: dict[int, list[dict[str, Any]]] = {}
    for r in reviews:
        num = int(r["pull_request_url"].rsplit("/", 1)[1])
        by_pr.setdefault(num, []).append(r)

    stats: dict[str, Any] = {
        "issues_and_prs": len(issues),
        "comments": len(comments),
        "review_comments": len(reviews),
        "excluded_threads": 0,
        "excluded_comments": 0,
        "excluded_commits": 0,
        "duplicates_removed": 0,
    }
    items: list[dict[str, str]] = []
    for issue in issues:
        num = issue["number"]
        if num == exclude_pr or ref.search(f"{issue.get('title')}\n{issue.get('body') or ''}"):
            stats["excluded_threads"] += 1
            continue
        kept_c = [c for c in by_issue.get(num, []) if not ref.search(c.get("body") or "")]
        kept_r = [r for r in by_pr.get(num, []) if not ref.search(r.get("body") or "")]
        stats["excluded_comments"] += (
            len(by_issue.get(num, [])) - len(kept_c) + len(by_pr.get(num, [])) - len(kept_r)
        )
        kind = "pr" if "pull_request" in issue else "issue"
        items.append(
            {
                "source_path": f"github/{kind}/{num}",
                "timestamp_or_turn": issue["created_at"],
                "text": _render_thread(issue, kept_c, kept_r),
            }
        )

    for item in _commit_items(repo_dir, base_commit, cutoff):
        if ref.search(item["text"]):
            stats["excluded_commits"] += 1
            continue
        items.append(item)

    seen: set[str] = set()
    unique = []
    for item in sorted(items, key=lambda x: _parse(x["timestamp_or_turn"])):
        digest = hashlib.sha256(item["text"].encode()).hexdigest()
        if digest in seen:
            stats["duplicates_removed"] += 1
            continue
        seen.add(digest)
        unique.append(item)
    stats["gh_live_calls"] = gh.live_calls
    return unique, stats


def fit_to_budget(
    l2_items: list[dict[str, str]], other_layers_tokens: int, max_tokens: int = MAX_BUNDLE_TOKENS
) -> tuple[list[dict[str, str]], int]:
    """Drop the oldest L2 items until the bundle fits; return (kept, n_dropped)."""
    enc = get_encoder()
    sizes = [count_tokens(i["text"], enc) + RECORD_OVERHEAD_TOKENS for i in l2_items]
    budget = max_tokens - other_layers_tokens
    total = sum(sizes)
    start = 0
    while total > budget and start < len(sizes):
        total -= sizes[start]
        start += 1
    return l2_items[start:], start


def leak_check(l2_items: list[dict[str, str]], cutoff_iso: str, repo: str, pr_number: int) -> None:
    cutoff = _parse(cutoff_iso)
    ref = _ref_pattern(repo, pr_number)
    for item in l2_items:
        if _parse(item["timestamp_or_turn"]) >= cutoff:
            raise AssertionError(f"L2 record dated at/after cutoff: {item['source_path']}")
        if item["source_path"].endswith(f"/{pr_number}") or ref.search(item["text"]):
            raise AssertionError(f"L2 record references fix PR #{pr_number}: {item['source_path']}")
