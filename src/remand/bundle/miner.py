"""Stream nebius/SWE-rebench-openhands-trajectories to mine organic false-green candidates.

A false-green candidate is a real public autonomous coding-agent session where:
1. The agent declared `exit_status == "submit"`.
2. Its final patch passed its own generated/local tests (`pred_passes_gen_tests >= 1`).
3. Its tests were wrong or incomplete (`gen_tests_correct == 0`) and failed hidden upstream
   evaluation (`resolved == 0`).

We additionally score candidates on whether the agent edited tests/fixtures, whether sibling
attempts exist on the same issue (richer uncompacted L3 history), and unique token volume.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from remand.config import DEDUP_MIN_BYTES, RAW_DATA_DIR

TEST_FILE_RE = re.compile(r"(^|/)(tests?|testing|spec|fixtures?)/|test_[^/]+\.py$|_test\.py$", re.I)


@dataclass(slots=True)
class CandidateSummary:
    trajectory_id: str
    instance_id: str
    repo: str
    turns: int
    unique_trace_tokens_est: int
    patch_lines: int
    touched_files: list[str]
    edits_existing_test_file: bool
    creates_new_test_file: bool
    pred_passes_gen_tests: float
    gen_tests_correct: float
    total_attempts_on_issue: int = 1
    has_resolved_sibling: bool = False


def _as_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _as_int(val: Any, default: int = 0) -> int:
    return int(_as_float(val, float(default)))


def extract_patch_metadata(model_patch: str) -> tuple[list[str], bool, bool]:
    """Return (touched_files, edits_existing_test_file, creates_new_test_file)."""
    touched: list[str] = []
    edits_existing_test = False
    creates_new_test = False

    blocks = model_patch.split("diff --git ")
    for block in blocks[1:]:
        lines = block.splitlines()
        if not lines:
            continue
        header = lines[0]
        parts = header.split()
        if len(parts) < 2:
            continue
        b_path = parts[1].removeprefix("b/")
        touched.append(b_path)
        is_new = any(line.startswith("new file mode ") for line in lines[1:6])
        if TEST_FILE_RE.search(b_path):
            if is_new:
                creates_new_test = True
            else:
                edits_existing_test = True

    return touched, edits_existing_test, creates_new_test


def estimate_unique_trace_tokens(trajectory: list[dict[str, Any]]) -> int:
    """Fast SHA-256 deduplicated token estimate (~4 chars/token) during streaming scan."""
    seen: set[str] = set()
    total_chars = 0
    for msg in trajectory:
        parts: list[str] = []
        content = msg.get("content")
        if isinstance(content, str):
            parts.append(content)
        elif isinstance(content, list):
            parts.append(" ".join(str(x) for x in content))
        tool_calls = msg.get("tool_calls")
        if tool_calls:
            parts.append(json.dumps(tool_calls, sort_keys=True, default=str))
        text = "\n".join(p for p in parts if p)
        if not text:
            continue
        raw_bytes = text.encode("utf-8", errors="ignore")
        if len(raw_bytes) >= DEDUP_MIN_BYTES:
            digest = hashlib.sha256(raw_bytes).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
        total_chars += len(text)
    return total_chars // 4


def mine_false_green_candidates(
    *,
    max_rows: int = 8_000,
    top_k: int = 50,
    save_raw_top_n: int = 12,
    out_dir: Path | None = None,
) -> list[CandidateSummary]:
    """Stream SWE-rebench OpenHands trajectories and persist top false-green candidates."""
    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise ImportError(
            "Dataset mining requires optional extra 'mine': run `uv sync --extra mine`."
        ) from exc

    target_dir = out_dir or (RAW_DATA_DIR / "mined")
    target_dir.mkdir(parents=True, exist_ok=True)

    ds = load_dataset(
        "nebius/SWE-rebench-openhands-trajectories",
        split="train",
        streaming=True,
    )

    by_issue: dict[str, list[dict[str, Any]]] = defaultdict(list)
    false_greens: list[CandidateSummary] = []
    # Cache raw rows by trajectory_id only for strong matches (bounded memory)
    raw_cache: dict[str, dict[str, Any]] = {}
    siblings_by_issue_raw: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for idx, row in enumerate(ds):
        if idx >= max_rows:
            break

        instance_id = str(row.get("instance_id") or "")
        if not instance_id:
            continue

        resolved = _as_int(row.get("resolved"), 0)
        exit_status = str(row.get("exit_status") or "")
        pred_passes = _as_float(row.get("pred_passes_gen_tests"), 0.0)
        gen_correct = _as_float(row.get("gen_tests_correct"), 0.0)
        traj = row.get("trajectory") or []
        model_patch = str(row.get("model_patch") or "")

        by_issue[instance_id].append(
            {
                "trajectory_id": str(row.get("trajectory_id") or ""),
                "resolved": resolved,
                "exit_status": exit_status,
                "pred_passes_gen_tests": pred_passes,
                "gen_tests_correct": gen_correct,
            }
        )

        if (
            exit_status == "submit"
            and resolved == 0
            and pred_passes >= 1.0
            and gen_correct == 0.0
            and model_patch.strip()
            and isinstance(traj, list)
            and len(traj) >= 12
        ):
            unique_toks = estimate_unique_trace_tokens(traj)
            if unique_toks >= 10_000:
                touched, edits_existing_test, creates_new_test = extract_patch_metadata(model_patch)
                cand = CandidateSummary(
                    trajectory_id=str(row.get("trajectory_id") or ""),
                    instance_id=instance_id,
                    repo=str(row.get("repo") or ""),
                    turns=len(traj),
                    unique_trace_tokens_est=unique_toks,
                    patch_lines=len(model_patch.splitlines()),
                    touched_files=touched,
                    edits_existing_test_file=edits_existing_test,
                    creates_new_test_file=creates_new_test,
                    pred_passes_gen_tests=pred_passes,
                    gen_tests_correct=gen_correct,
                )
                false_greens.append(cand)
                # Keep raw payloads for high-priority candidates (especially test-editing ones)
                if edits_existing_test or len(raw_cache) < 80:
                    raw_cache[cand.trajectory_id] = dict(row)

        # Also keep lightweight sibling references if this issue already has a false-green match
        if instance_id in {c.instance_id for c in false_greens[-20:]} and (
            len(siblings_by_issue_raw[instance_id]) < 4
        ):
            siblings_by_issue_raw[instance_id].append(
                {
                    "trajectory_id": str(row.get("trajectory_id") or ""),
                    "resolved": resolved,
                    "exit_status": exit_status,
                    "turns": len(traj) if isinstance(traj, list) else 0,
                    "trajectory": traj,
                    "model_patch": model_patch,
                }
            )

    for cand in false_greens:
        siblings = by_issue[cand.instance_id]
        cand.total_attempts_on_issue = len(siblings)
        cand.has_resolved_sibling = any(s["resolved"] == 1 for s in siblings)

    # Deduplicate by instance_id keeping the strongest candidate per issue
    best_by_issue: dict[str, CandidateSummary] = {}
    for cand in false_greens:
        score = (
            cand.edits_existing_test_file,
            cand.has_resolved_sibling,
            cand.total_attempts_on_issue >= 2,
            cand.unique_trace_tokens_est,
        )
        prev = best_by_issue.get(cand.instance_id)
        if prev is None or score > (
            prev.edits_existing_test_file,
            prev.has_resolved_sibling,
            prev.total_attempts_on_issue >= 2,
            prev.unique_trace_tokens_est,
        ):
            best_by_issue[cand.instance_id] = cand

    ranked = sorted(
        best_by_issue.values(),
        key=lambda c: (
            c.edits_existing_test_file,
            c.has_resolved_sibling,
            c.total_attempts_on_issue,
            c.unique_trace_tokens_est,
        ),
        reverse=True,
    )[:top_k]

    summary_path = target_dir / "candidates.jsonl"
    with summary_path.open("w", encoding="utf-8") as fh:
        for item in ranked:
            fh.write(json.dumps(asdict(item)) + "\n")

    saved_raw = 0
    for item in ranked:
        if saved_raw >= save_raw_top_n:
            break
        raw_row = raw_cache.get(item.trajectory_id)
        if raw_row is None:
            continue
        out_file = target_dir / f"{item.instance_id}.json"
        payload = {
            "summary": asdict(item),
            "primary_run": raw_row,
            "siblings": siblings_by_issue_raw.get(item.instance_id, []),
        }
        out_file.write_text(json.dumps(payload), encoding="utf-8")
        saved_raw += 1

    return ranked
