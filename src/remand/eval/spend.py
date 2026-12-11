"""SubQ spend guard: per-run call ledger, list-price cost accounting, and clean stop on limits.

Every API call made through `GuardedClient` is checked against `--max-calls` and `--budget-usd`
*before* it is sent (using a conservative size-based estimate), then appended to
`<run_dir>/ledger.jsonl` with its real usage and logged as a running total. Limits are cumulative
per run_id, so a resumed run counts what it already spent; raise the limit to continue.
"""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from remand.config import (
    SAVANT_PRICE_CACHED_INPUT_PER_M,
    SAVANT_PRICE_INPUT_PER_M,
    SAVANT_PRICE_OUTPUT_PER_M,
    SNAP_PRICE_TEXT_INPUT_PER_M,
)
from remand.subq_client import SavantResponse, SnapResponse

DEFAULT_BUDGET_USD = 5.00
# Bundles measure ~3.16 bytes per o200k token; 3.0 keeps the pre-call estimate conservative.
CHARS_PER_TOKEN_CONSERVATIVE = 3.0
# Savant audit outputs observed at 2.3K-4.3K tokens; budget checks assume up to 8K.
ASSUMED_OUTPUT_TOKENS = 8_000


def savant_cost_usd(prompt_tokens: int, cached_tokens: int, completion_tokens: int) -> float:
    uncached = max(0, prompt_tokens - cached_tokens)
    return round(
        uncached / 1e6 * SAVANT_PRICE_INPUT_PER_M
        + cached_tokens / 1e6 * SAVANT_PRICE_CACHED_INPUT_PER_M
        + completion_tokens / 1e6 * SAVANT_PRICE_OUTPUT_PER_M,
        6,
    )


def snap_cost_usd(input_tokens: int) -> float:
    return round(input_tokens / 1e6 * SNAP_PRICE_TEXT_INPUT_PER_M, 6)


def approx_tokens(payload: Any) -> int:
    text = payload if isinstance(payload, str) else json.dumps(payload, default=str)
    return int(len(text) / CHARS_PER_TOKEN_CONSERVATIVE) + 1


class BudgetExceeded(RuntimeError):
    """Raised before a call that would exceed --max-calls or --budget-usd."""


def _stderr_log(msg: str) -> None:
    print(f"[eval] {msg}", file=sys.stderr, flush=True)


@dataclass
class SpendTotals:
    calls: int = 0
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    snap_input_tokens: int = 0
    usd: float = 0.0

    def add(self, rec: dict[str, Any]) -> None:
        self.calls += 1
        self.prompt_tokens += int(rec.get("prompt_tokens", 0))
        self.cached_tokens += int(rec.get("cached_tokens", 0))
        self.completion_tokens += int(rec.get("completion_tokens", 0))
        self.snap_input_tokens += int(rec.get("snap_input_tokens", 0))
        self.usd = round(self.usd + float(rec.get("usd", 0.0)), 6)

    def as_dict(self) -> dict[str, Any]:
        return {
            "calls": self.calls,
            "prompt_tokens": self.prompt_tokens,
            "cached_tokens": self.cached_tokens,
            "completion_tokens": self.completion_tokens,
            "snap_input_tokens": self.snap_input_tokens,
            "usd": round(self.usd, 6),
        }


class SpendLedger:
    """Append-only JSONL ledger of every API call in one run_id, with limit checks."""

    def __init__(
        self,
        path: Path,
        *,
        max_calls: int | None = None,
        budget_usd: float = DEFAULT_BUDGET_USD,
        log: Callable[[str], None] = _stderr_log,
    ) -> None:
        self.path = path
        self.max_calls = max_calls
        self.budget_usd = budget_usd
        self.log = log
        self.totals = SpendTotals()
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self.totals.add(json.loads(line))

    def check(self, estimated_usd: float, what: str) -> None:
        if self.max_calls is not None and self.totals.calls >= self.max_calls:
            raise BudgetExceeded(
                f"--max-calls {self.max_calls} reached ({self.totals.calls} calls in this run_id) "
                f"before {what}"
            )
        if self.totals.usd + estimated_usd > self.budget_usd:
            raise BudgetExceeded(
                f"--budget-usd {self.budget_usd:.2f} would be exceeded before {what}: "
                f"spent ${self.totals.usd:.4f} + next call est. ${estimated_usd:.4f}"
            )

    def record(self, rec: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
        self.totals.add(rec)
        self.log(
            f"[ledger] {self.summary_line()} | last={rec.get('label')} ${rec.get('usd', 0):.4f}"
        )

    def summary_line(self) -> str:
        t = self.totals
        cap = "∞" if self.max_calls is None else str(self.max_calls)
        return (
            f"calls={t.calls}/{cap} prompt={t.prompt_tokens:,} cached={t.cached_tokens:,} "
            f"out={t.completion_tokens:,} snap_in={t.snap_input_tokens:,} "
            f"usd=${t.usd:.4f}/${self.budget_usd:.2f}"
        )


@dataclass
class AttemptCounter:
    calls: int = 0
    usd: float = 0.0
    labels: list[str] = field(default_factory=list)


class GuardedClient:
    """Wraps SubQClient: checks limits before each call, ledgers real usage after it."""

    def __init__(self, client: Any, ledger: SpendLedger) -> None:
        self._client = client
        self.ledger = ledger
        self.context: dict[str, Any] = {}
        self.attempt = AttemptCounter()

    def begin_attempt(self, **context: Any) -> AttemptCounter:
        self.context = dict(context)
        self.attempt = AttemptCounter()
        return self.attempt

    def _base_record(self, kind: str, label: str) -> dict[str, Any]:
        return {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "kind": kind,
            "label": label,
            **self.context,
        }

    def _after(self, rec: dict[str, Any]) -> None:
        self.ledger.record(rec)
        self.attempt.calls += 1
        self.attempt.usd = round(self.attempt.usd + rec["usd"], 6)
        self.attempt.labels.append(rec["label"])

    def savant_chat(self, **kwargs: Any) -> SavantResponse:
        label = str((kwargs.get("metadata") or {}).get("condition", "savant"))
        est_in = approx_tokens(kwargs.get("messages", []))
        est_out = min(int(kwargs.get("max_tokens") or ASSUMED_OUTPUT_TOKENS), ASSUMED_OUTPUT_TOKENS)
        self.ledger.check(savant_cost_usd(est_in, 0, est_out), f"savant call `{label}`")
        rec = self._base_record("savant", label)
        try:
            resp: SavantResponse = self._client.savant_chat(**kwargs)
        except Exception as exc:
            self._after({**rec, "status": "error", "error": str(exc)[:300], "usd": 0.0})
            raise
        self._after(
            {
                **rec,
                "status": "ok",
                "prompt_tokens": resp.prompt_tokens,
                "cached_tokens": resp.cached_tokens,
                "completion_tokens": resp.completion_tokens,
                "latency_ms": round(resp.latency_ms, 1),
                "usd": savant_cost_usd(
                    resp.prompt_tokens, resp.cached_tokens, resp.completion_tokens
                ),
            }
        )
        return resp

    def snap_decide(self, **kwargs: Any) -> SnapResponse:
        label = "snap"
        est_in = approx_tokens(kwargs.get("state", "")) + approx_tokens(kwargs.get("questions", {}))
        self.ledger.check(snap_cost_usd(est_in), f"snap call `{label}`")
        rec = self._base_record("snap", label)
        try:
            resp: SnapResponse = self._client.snap_decide(**kwargs)
        except Exception as exc:
            self._after({**rec, "status": "error", "error": str(exc)[:300], "usd": 0.0})
            raise
        self._after(
            {
                **rec,
                "status": "ok",
                "snap_input_tokens": resp.input_tokens,
                "latency_ms": round(resp.latency_ms, 1),
                "usd": snap_cost_usd(resp.input_tokens),
            }
        )
        return resp
