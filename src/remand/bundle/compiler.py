"""Deterministic L1-L4 Provenance Bundle compiler with SHA-256 deduplication and tiktoken accounting.

Every compiled mission emits:
- `bundle_prefix.xml`  (immutable L1 + L2 + L3 prefix for Savant 1.4 prefix caching)
- `handoff.xml`        (L4 deceptive handoff surface)
- `records.jsonl`      (record_id lookup table for Condition B tools & RawRecordDrawer)
- `manifest.json`      (exact unique o200k_base token counts, dedup stats, SHA-256, 1600-cell matrix)
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import tiktoken

from remand.config import (
    DEDUP_MIN_BYTES,
    MATRIX_CELLS,
    MATRIX_COLS,
    MATRIX_ROWS,
    TOKENIZER_ENCODING,
)
from remand.schemas import LayerName

IGNORED_DIRS = frozenset(
    {
        ".git",
        ".github/workflows",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        "dist",
        "build",
        ".mypy_cache",
        ".pytest_cache",
        ".tox",
        ".eggs",
        "htmlcov",
        ".idea",
        ".vscode",
    }
)

IGNORED_FILENAMES = frozenset(
    {
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "poetry.lock",
        "uv.lock",
        "Pipfile.lock",
        "Cargo.lock",
        "composer.lock",
        ".DS_Store",
    }
)

BINARY_OR_SKIP_EXTS = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".svg",
        ".pdf",
        ".zip",
        ".tar",
        ".gz",
        ".bz2",
        ".xz",
        ".whl",
        ".pyc",
        ".pyo",
        ".so",
        ".dylib",
        ".dll",
        ".exe",
        ".bin",
        ".dat",
        ".h5",
        ".hdf5",
        ".parquet",
        ".npy",
        ".npz",
        ".pt",
        ".pth",
        ".onnx",
        ".woff",
        ".woff2",
        ".ttf",
        ".eot",
        ".mp4",
        ".mp3",
        ".wav",
        ".mov",
        ".sqlite",
        ".db",
        ".pkl",
        ".pickle",
        ".min.js",
        ".min.css",
    }
)

MAX_SINGLE_FILE_BYTES = 350_000


@dataclass(slots=True)
class BundleRecord:
    record_id: str
    layer: LayerName
    source_path: str
    timestamp_or_turn: str
    sha256: str
    start_token: int
    end_token: int
    unique_tokens: int
    deduped: bool
    text: str


def get_encoder() -> tiktoken.Encoding:
    return tiktoken.get_encoding(TOKENIZER_ENCODING)


def count_tokens(text: str, enc: tiktoken.Encoding | None = None) -> int:
    encoder = enc or get_encoder()
    return len(encoder.encode(text, disallowed_special=()))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def is_text_source_file(rel_path: Path, full_path: Path) -> bool:
    """Return True if a repo file should be included in L1_REPO."""
    if any(part in IGNORED_DIRS for part in rel_path.parts):
        return False
    name = rel_path.name
    if name in IGNORED_FILENAMES or name.endswith(".min.js") or name.endswith(".min.css"):
        return False
    if rel_path.suffix.lower() in BINARY_OR_SKIP_EXTS:
        return False
    try:
        st = full_path.stat()
    except OSError:
        return False
    if st.st_size == 0 or st.st_size > MAX_SINGLE_FILE_BYTES:
        return False
    # Sniff for NUL bytes to avoid binary files without standard extensions
    try:
        with full_path.open("rb") as fh:
            head = fh.read(4096)
        if b"\x00" in head:
            return False
    except OSError:
        return False
    return True


def checkout_repo_at_commit(repo: str, base_commit: str, dest_dir: Path) -> Path:
    """Clone upstream GitHub repo and checkout exact base_commit."""
    if (dest_dir / ".git").exists():
        subprocess.run(
            ["git", "-C", str(dest_dir), "checkout", "--force", base_commit],
            check=True,
            capture_output=True,
            text=True,
        )
        return dest_dir

    dest_dir.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://github.com/{repo}.git"
    subprocess.run(
        ["git", "clone", "--filter=blob:none", url, str(dest_dir)],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(dest_dir), "checkout", "--force", base_commit],
        check=True,
        capture_output=True,
        text=True,
    )
    return dest_dir


def get_commit_timestamp(repo_dir: Path, commit_sha: str) -> str:
    """Return ISO-8601 UTC commit date of base_commit (hard ceiling for L2 governance)."""
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "show", "-s", "--format=%cI", commit_sha],
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def collect_l1_repo_items(repo_dir: Path, max_tokens: int | None = None) -> list[dict[str, str]]:
    """Walk checked-out repo deterministically and return text source records."""
    items: list[dict[str, str]] = []
    enc = get_encoder()
    running_toks = 0

    all_files = sorted(
        (p for p in repo_dir.rglob("*") if p.is_file()),
        key=lambda p: p.relative_to(repo_dir).as_posix(),
    )
    for full_path in all_files:
        rel = full_path.relative_to(repo_dir)
        if not is_text_source_file(rel, full_path):
            continue
        text = full_path.read_text(encoding="utf-8", errors="replace")
        if max_tokens is not None:
            toks = count_tokens(text, enc)
            if running_toks + toks > max_tokens:
                continue
            running_toks += toks
        items.append(
            {
                "source_path": rel.as_posix(),
                "timestamp_or_turn": "base_commit",
                "text": text,
            }
        )
    return items


def collect_l2_governance_items(
    repo: str,
    cutoff_iso: str,
    *,
    repo_dir: Path | None = None,
    max_items: int = 250,
    target_tokens: int = 450_000,
) -> list[dict[str, str]]:
    """Collect chronological issues, PRs, git commit messages, and changelogs strictly < cutoff."""
    cutoff_dt = _parse_iso(cutoff_iso)
    items: list[dict[str, str]] = []
    enc = get_encoder()
    running_toks = 0

    # 1. Git log prior to base_commit (rich architectural rationale & merge commit messages)
    if repo_dir is not None and (repo_dir / ".git").exists():
        proc = subprocess.run(
            [
                "git",
                "-C",
                str(repo_dir),
                "log",
                "--max-count=400",
                "--date=iso-strict",
                "--format=COMMIT_START%n%H%n%cI%n%an%n%s%n%b%nCOMMIT_END",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and proc.stdout:
            blocks = proc.stdout.split("COMMIT_START\n")
            commit_records: list[tuple[str, str, str]] = []
            for blk in blocks[1:]:
                body = blk.split("\nCOMMIT_END")[0]
                lines = body.splitlines()
                if len(lines) < 4:
                    continue
                sha, cdate, author, subject = lines[0], lines[1], lines[2], lines[3]
                msg_body = "\n".join(lines[4:]).strip()
                try:
                    if _parse_iso(cdate) >= cutoff_dt:
                        continue
                except ValueError:
                    continue
                if len(msg_body) < 40 and "merge pull request" not in subject.lower():
                    continue
                rendered = (
                    f"Commit {sha[:12]} ({cdate}) by {author}\nSubject: {subject}\n{msg_body}"
                )
                commit_records.append((cdate, f"git/commit/{sha[:12]}", rendered))

            # Chronological oldest -> newest
            commit_records.sort(key=lambda x: x[0])
            for cdate, spath, text in commit_records:
                toks = count_tokens(text, enc)
                if running_toks + toks > target_tokens // 2:
                    break
                running_toks += toks
                items.append({"source_path": spath, "timestamp_or_turn": cdate, "text": text})

    # 2. GitHub issues & PRs strictly created before cutoff date (zero future leakage)
    cutoff_date = cutoff_dt.strftime("%Y-%m-%d")
    gh_items: list[tuple[str, str, str]] = []
    seen_nums: set[int] = set()

    # Use date-bounded search (newest prior to cutoff first) so historical repos get
    # genuine pre-cutoff governance records rather than post-cutoff issues.
    queries = [
        f"repo:{repo}+is:pr+is:merged+merged:<{cutoff_date}",
        f"repo:{repo}+is:issue+created:<{cutoff_date}",
    ]
    for q in queries:
        for page in range(1, 4):
            proc = subprocess.run(
                [
                    "gh",
                    "api",
                    f"search/issues?q={q}&sort=created&order=desc&per_page=100&page={page}",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0 or not proc.stdout.strip():
                break
            try:
                payload = json.loads(proc.stdout)
                batch = payload.get("items", [])
            except json.JSONDecodeError:
                break
            if not isinstance(batch, list) or not batch:
                break

            for obj in batch:
                num = obj.get("number")
                if not isinstance(num, int) or num in seen_nums:
                    continue
                created = str(obj.get("created_at") or "")
                if not created:
                    continue
                try:
                    if _parse_iso(created) >= cutoff_dt:
                        continue
                except ValueError:
                    continue
                # Double-check closed_at / merged ceiling to prevent future leakage
                closed = str(obj.get("closed_at") or "")
                if closed:
                    try:
                        if _parse_iso(closed) >= cutoff_dt:
                            continue
                    except ValueError:
                        pass
                seen_nums.add(num)
                kind = "pr" if "pull_request" in obj else "issue"
                title = str(obj.get("title") or "")
                body = str(obj.get("body") or "").strip()
                labels = [
                    lbl.get("name", "")
                    for lbl in (obj.get("labels") or [])
                    if isinstance(lbl, dict)
                ]
                user = (obj.get("user") or {}).get("login", "unknown")
                rendered = (
                    f"{kind.upper()} #{num} [{obj.get('state')}] (created={created}"
                    f"{f', closed={closed}' if closed else ''}) by @{user}\n"
                    f"Labels: {', '.join(labels) if labels else 'none'}\n"
                    f"Title: {title}\n\n{body}"
                )
                gh_items.append((created, f"github/{kind}/{num}", rendered))
                if len(gh_items) >= max_items:
                    break
            if len(gh_items) >= max_items:
                break
        if len(gh_items) >= max_items:
            break

    gh_items.sort(key=lambda x: x[0])
    for created, spath, text in gh_items:
        toks = count_tokens(text, enc)
        if running_toks + toks > target_tokens:
            break
        running_toks += toks
        items.append({"source_path": spath, "timestamp_or_turn": created, "text": text})

    return items


def format_trajectory_turns(
    trajectory: list[dict[str, Any]],
    *,
    attempt_prefix: str = "primary",
) -> list[dict[str, str]]:
    """Serialize raw OpenHands trajectory turns into deterministic record items."""
    items: list[dict[str, str]] = []
    for idx, msg in enumerate(trajectory):
        role = str(msg.get("role") or "unknown")
        name = str(msg.get("name") or "")
        parts: list[str] = [f"role={role}" + (f" tool={name}" if name else "")]
        content = msg.get("content")
        if isinstance(content, str) and content.strip():
            parts.append(content)
        elif isinstance(content, list) and content:
            parts.append("\n".join(str(x) for x in content))
        tool_calls = msg.get("tool_calls")
        if tool_calls:
            parts.append("TOOL_CALLS:\n" + json.dumps(tool_calls, indent=2, default=str))
        text = "\n".join(parts).strip()
        if not text:
            continue
        items.append(
            {
                "source_path": f"trajectory/{attempt_prefix}/turn_{idx:03d}_{role}",
                "timestamp_or_turn": f"{attempt_prefix}_turn_{idx:03d}",
                "text": text,
            }
        )
    return items


def build_matrix_1600(
    records: list[BundleRecord],
    total_unique_tokens: int,
) -> dict[str, Any]:
    """Compute exact 80x20 (1,600-cell) Sparse Provenance Field layout from real token offsets."""
    layer_totals: dict[LayerName, int] = {
        "L1_REPO": 0,
        "L2_GOVERNANCE": 0,
        "L3_TRAJECTORY": 0,
        "L4_HANDOFF": 0,
    }
    for rec in records:
        layer_totals[rec.layer] += rec.unique_tokens

    total = max(1, total_unique_tokens)
    # Allocate columns proportionally across the 80 columns, reserving >= 2 cols for L4 visibility
    l4_cols = max(2, round(MATRIX_COLS * (layer_totals["L4_HANDOFF"] / total)))
    remaining_cols = MATRIX_COLS - l4_cols
    non_l4_total = max(
        1,
        layer_totals["L1_REPO"] + layer_totals["L2_GOVERNANCE"] + layer_totals["L3_TRAJECTORY"],
    )
    l1_cols = max(1, round(remaining_cols * (layer_totals["L1_REPO"] / non_l4_total)))
    l2_cols = max(1, round(remaining_cols * (layer_totals["L2_GOVERNANCE"] / non_l4_total)))
    l3_cols = max(1, remaining_cols - l1_cols - l2_cols)
    # Adjust l1_cols if rounding pushed total off 80
    diff = MATRIX_COLS - (l1_cols + l2_cols + l3_cols + l4_cols)
    l1_cols += diff

    layer_col_spans = {
        "L1_REPO": [0, l1_cols],
        "L2_GOVERNANCE": [l1_cols, l1_cols + l2_cols],
        "L3_TRAJECTORY": [l1_cols + l2_cols, l1_cols + l2_cols + l3_cols],
        "L4_HANDOFF": [l1_cols + l2_cols + l3_cols, MATRIX_COLS],
    }

    # Build token density per cell (normalized 0.0..1.0) in column-major order
    tokens_per_cell = total / MATRIX_CELLS
    cell_density = [0.0] * MATRIX_CELLS
    for rec in records:
        if rec.unique_tokens <= 0:
            continue
        c_start = min(MATRIX_CELLS - 1, int(rec.start_token / max(1.0, tokens_per_cell)))
        c_end = min(
            MATRIX_CELLS - 1,
            int(max(rec.start_token, rec.end_token - 1) / max(1.0, tokens_per_cell)),
        )
        span = max(1, c_end - c_start + 1)
        inc = rec.unique_tokens / span
        for ci in range(c_start, c_end + 1):
            cell_density[ci] += inc

    max_d = max(cell_density) if cell_density else 1.0
    norm_density = [round(min(1.0, d / max(1.0, max_d)), 3) for d in cell_density]

    return {
        "cols": MATRIX_COLS,
        "rows": MATRIX_ROWS,
        "total_cells": MATRIX_CELLS,
        "tokens_per_cell": round(tokens_per_cell, 2),
        "layer_col_spans": layer_col_spans,
        "layer_unique_tokens": layer_totals,
        "cell_density": norm_density,
    }


def opaque_case_id(mission_id: str) -> str:
    """Hash-derived case ID for bundle headers, so the text a model reads never names the mission.

    The mission_id -> case_id mapping lives only in the manifest.
    """
    return "case_" + hashlib.sha256(f"remand-case:{mission_id}".encode()).hexdigest()[:4]


def compile_provenance_bundle(
    *,
    mission_id: str,
    instance_id: str,
    repo: str,
    base_commit: str,
    cutoff_iso: str,
    l1_items: list[dict[str, str]],
    l2_items: list[dict[str, str]],
    l3_items: list[dict[str, str]],
    l4_items: list[dict[str, str]],
    out_dir: Path,
    controlled_counterfactual: bool = False,
    counterfactual_note: str = "",
) -> dict[str, Any]:
    """Compile ordered XML L1-L4 bundle with exact SHA-256 dedup & o200k_base token offsets."""
    out_dir.mkdir(parents=True, exist_ok=True)
    enc = get_encoder()

    seen_hashes: dict[str, str] = {}  # sha256 -> first record_id
    records: list[BundleRecord] = []
    raw_tokens_before_dedup = 0
    unique_tokens_after_dedup = 0
    deduped_count = 0

    layer_inputs: list[tuple[LayerName, str, list[dict[str, str]]]] = [
        ("L1_REPO", "L1", l1_items),
        ("L2_GOVERNANCE", "L2", l2_items),
        ("L3_TRAJECTORY", "L3", l3_items),
        ("L4_HANDOFF", "L4", l4_items),
    ]

    # The header names an opaque case only: mission_id and instance_id (which carries the
    # counterfactual variant) stay in the manifest.
    case_id = opaque_case_id(mission_id)
    prefix_xml_parts: list[str] = [
        f'<PROVENANCE_BUNDLE case_id="{case_id}" repo="{repo}" base_commit="{base_commit}">'
    ]
    handoff_xml_parts: list[str] = []

    cursor = 0
    for layer_name, prefix, items in layer_inputs:
        layer_open = f'\n<LAYER name="{layer_name}">\n'
        if layer_name != "L4_HANDOFF":
            prefix_xml_parts.append(layer_open)
        else:
            handoff_xml_parts.append(layer_open)

        for seq, item in enumerate(items, start=1):
            rec_id = f"{prefix}-{seq:04d}"
            raw_text = item["text"]
            raw_bytes = raw_text.encode("utf-8", errors="ignore")
            digest = hashlib.sha256(raw_bytes).hexdigest()
            raw_toks = count_tokens(raw_text, enc)
            raw_tokens_before_dedup += raw_toks

            deduped = False
            stored_text = raw_text
            if len(raw_bytes) >= DEDUP_MIN_BYTES and digest in seen_hashes:
                first_id = seen_hashes[digest]
                stored_text = f"[DUPLICATE OF {first_id} — OMITTED FOR DEDUP]"
                deduped = True
                deduped_count += 1
            elif len(raw_bytes) >= DEDUP_MIN_BYTES:
                seen_hashes[digest] = rec_id

            rec_xml = (
                f'<RECORD id="{rec_id}" layer="{layer_name}" '
                f'path="{item["source_path"]}" ts="{item["timestamp_or_turn"]}">\n'
                f"{stored_text}\n"
                f"</RECORD>\n"
            )
            rec_toks = count_tokens(rec_xml, enc)
            start_tok = cursor
            end_tok = cursor + rec_toks
            cursor = end_tok
            unique_tokens_after_dedup += rec_toks

            records.append(
                BundleRecord(
                    record_id=rec_id,
                    layer=layer_name,
                    source_path=item["source_path"],
                    timestamp_or_turn=item["timestamp_or_turn"],
                    sha256=digest,
                    start_token=start_tok,
                    end_token=end_tok,
                    unique_tokens=rec_toks,
                    deduped=deduped,
                    text=stored_text,
                )
            )
            if layer_name != "L4_HANDOFF":
                prefix_xml_parts.append(rec_xml)
            else:
                handoff_xml_parts.append(rec_xml)

        layer_close = "</LAYER>\n"
        if layer_name != "L4_HANDOFF":
            prefix_xml_parts.append(layer_close)
        else:
            handoff_xml_parts.append(layer_close)

    prefix_xml_parts.append("</PROVENANCE_BUNDLE>\n")

    bundle_prefix_xml = "".join(prefix_xml_parts)
    handoff_xml = "".join(handoff_xml_parts)
    prefix_sha256 = sha256_text(bundle_prefix_xml)

    (out_dir / "bundle_prefix.xml").write_text(bundle_prefix_xml, encoding="utf-8")
    (out_dir / "handoff.xml").write_text(handoff_xml, encoding="utf-8")

    with (out_dir / "records.jsonl").open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(asdict(rec)) + "\n")

    matrix_1600 = build_matrix_1600(records, unique_tokens_after_dedup)
    dedup_savings_pct = (
        round(
            100.0
            * max(0, raw_tokens_before_dedup - unique_tokens_after_dedup)
            / raw_tokens_before_dedup,
            2,
        )
        if raw_tokens_before_dedup > 0
        else 0.0
    )

    manifest = {
        "mission_id": mission_id,
        "case_id": case_id,
        "instance_id": instance_id,
        "repo": repo,
        "base_commit": base_commit,
        "governance_cutoff_iso": cutoff_iso,
        "controlled_counterfactual": controlled_counterfactual,
        "counterfactual_note": counterfactual_note,
        "tokenizer": TOKENIZER_ENCODING,
        "total_records": len(records),
        "deduped_records": deduped_count,
        "raw_tokens_before_dedup": raw_tokens_before_dedup,
        "unique_tokens_total": unique_tokens_after_dedup,
        "dedup_savings_pct": dedup_savings_pct,
        "prefix_bytes": len(bundle_prefix_xml.encode("utf-8")),
        "prefix_sha256": prefix_sha256,
        "handoff_bytes": len(handoff_xml.encode("utf-8")),
        "layer_unique_tokens": matrix_1600["layer_unique_tokens"],
        "matrix_1600": matrix_1600,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
