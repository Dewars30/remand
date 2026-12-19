"""SubQ API client enforcing verified Savant 1.4 and Snap 1.3 constraints.

Guardrails enforced here (from docs.subq.ai):
- Versioned model IDs only (`subq-savant-1.4`, `subq-snap-1.3`) to stay in separate rate pools.
- Savant temperature locked (omitted or 1; anything else rejected before network call).
- Savant reasoning_effort restricted to {"low", "high", "max"} ("none" returns 400).
- Savant max_tokens >= 24,000 for audit calls (never max_completion_tokens).
- Snap limits validated locally (<= 256 questions, <= 2,500 options, <= 16 images).
- Exponential backoff with full jitter on HTTP 429, 503, and 529 (no Retry-After header).
- Explicit logging of `usage.prompt_tokens_details.cached_tokens` for prefix-cache proof.
"""

from __future__ import annotations

import json
import os
import random
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from remand.config import (
    SAVANT_DEFAULT_AUDIT_MAX_TOKENS,
    SAVANT_MIN_AUDIT_MAX_TOKENS,
    SAVANT_MODEL_ID,
    SAVANT_VALID_REASONING_EFFORTS,
    SNAP_MAX_CHOICE_OPTIONS,
    SNAP_MAX_IMAGES,
    SNAP_MAX_QUESTIONS,
    SNAP_MODEL_ID,
    SUBQ_CHAT_URL,
    SUBQ_DECISIONS_URL,
    SUBQ_FILES_URL,
    SUBQ_MODELS_URL,
)

RETRYABLE_STATUS_CODES = frozenset({429, 502, 503, 504, 529})


class SubQAPIError(RuntimeError):
    """Raised when a SubQ API request fails after retries or on non-retryable 4xx."""

    def __init__(self, status_code: int, message: str, payload: Any = None) -> None:
        super().__init__(f"SubQ API HTTP {status_code}: {message}")
        self.status_code = status_code
        self.payload = payload


@dataclass(slots=True)
class SavantResponse:
    """Normalized Savant 1.4 response with latency and prefix-cache telemetry."""

    model: str
    content: str
    finish_reason: str
    prompt_tokens: int
    cached_tokens: int
    completion_tokens: int
    latency_ms: float
    raw: dict[str, Any]
    reasoning_tokens: int = 0
    ttft_ms: float | None = None
    usage_reported: bool = True

    @property
    def cache_hit_ratio(self) -> float:
        if self.prompt_tokens <= 0:
            return 0.0
        return self.cached_tokens / self.prompt_tokens


@dataclass(slots=True)
class SnapResponse:
    """Normalized Snap 1.3 Decisions API response."""

    model: str
    answers: dict[str, Any]
    input_tokens: int
    output_tokens: int
    latency_ms: float
    raw: dict[str, Any]
    reasoning_tokens: int = 0
    ttft_ms: float | None = None
    usage_reported: bool = True


def validate_versioned_model(model: str, expected_prefix: str) -> str:
    """Reject `-latest` aliases so requests stay in SubQ's separate rate pools."""
    if model.endswith("-latest"):
        raise ValueError(
            f"Refusing alias '{model}'. Use explicit versioned model ID "
            f"(e.g. '{SAVANT_MODEL_ID}' or '{SNAP_MODEL_ID}') for separate rate pools."
        )
    if not model.startswith(expected_prefix):
        raise ValueError(f"Expected model starting with '{expected_prefix}', got '{model}'.")
    return model


def validate_snap_request(
    questions: dict[str, Any],
    images: list[dict[str, str]] | None = None,
) -> None:
    """Locally validate SubQ Snap 1.3 hard limits before making a network call."""
    if not (1 <= len(questions) <= SNAP_MAX_QUESTIONS):
        raise ValueError(
            f"Snap 1.3 requires 1..{SNAP_MAX_QUESTIONS} questions; got {len(questions)}."
        )
    for q_name, q_spec in questions.items():
        if len(q_name) > 100:
            raise ValueError(f"Snap question name exceeds 100 chars: '{q_name[:32]}...'")
        if q_spec.get("type") == "choice":
            criteria = q_spec.get("criteria")
            if not isinstance(criteria, dict) or not (
                2 <= len(criteria) <= SNAP_MAX_CHOICE_OPTIONS
            ):
                count = len(criteria) if isinstance(criteria, dict) else 0
                raise ValueError(
                    f"Snap choice question '{q_name}' requires 2..{SNAP_MAX_CHOICE_OPTIONS} "
                    f"options; got {count}."
                )
    if images is not None and len(images) > SNAP_MAX_IMAGES:
        raise ValueError(f"Snap 1.3 supports at most {SNAP_MAX_IMAGES} images; got {len(images)}.")


class SubQClient:
    """Synchronous HTTPX client for SubQ Savant 1.4 and Snap 1.3 with jittered retries."""

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: float = 600.0,
        max_retries: int = 6,
        base_backoff_seconds: float = 1.5,
        max_backoff_seconds: float = 45.0,
    ) -> None:
        key = api_key or os.environ.get("SUBQ_API_KEY", "").strip()
        if not key:
            raise OSError(
                "SUBQ_API_KEY is not set. Run via `doppler run -- uv run remand ...` "
                "or export SUBQ_API_KEY in the environment."
            )
        self._api_key = key
        self._max_retries = max_retries
        self._base_backoff = base_backoff_seconds
        self._max_backoff = max_backoff_seconds
        self._http = httpx.Client(
            timeout=httpx.Timeout(timeout_seconds, connect=30.0),
            headers={"Authorization": f"Bearer {self._api_key}"},
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> SubQClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _request_with_retry(
        self,
        method: str,
        url: str,
        *,
        json_body: dict[str, Any] | None = None,
        files: Any = None,
        data: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[dict[str, Any], float]:
        """Execute an HTTP request with full-jitter exponential backoff on 429/529/5xx."""
        last_error: SubQAPIError | None = None
        for attempt in range(self._max_retries + 1):
            t0 = time.perf_counter()
            try:
                resp = self._http.request(
                    method,
                    url,
                    json=json_body,
                    files=files,
                    data=data,
                    headers=headers,
                )
            except httpx.HTTPError as exc:
                if attempt >= self._max_retries:
                    raise SubQAPIError(0, f"Transport error: {exc}") from exc
                self._sleep_jitter(attempt)
                continue

            latency_ms = (time.perf_counter() - t0) * 1000.0

            if 200 <= resp.status_code < 300:
                return resp.json(), latency_ms

            try:
                err_payload = resp.json()
            except Exception:
                err_payload = resp.text

            last_error = SubQAPIError(resp.status_code, str(err_payload), err_payload)
            if resp.status_code in RETRYABLE_STATUS_CODES and attempt < self._max_retries:
                print(
                    f"[subq_client] HTTP {resp.status_code} on {url} (attempt {attempt + 1}/{self._max_retries + 1}); retrying...",
                    file=sys.stderr,
                    flush=True,
                )
                self._sleep_jitter(attempt)
                continue
            raise last_error

        assert last_error is not None
        raise last_error

    def _stream_chat_with_retry(
        self,
        url: str,
        *,
        json_body: dict[str, Any],
        model: str,
        headers: dict[str, str] | None = None,
    ) -> SavantResponse:
        """Stream an SSE chat completion, retrying only before any delta is received."""
        last_error: SubQAPIError | None = None
        for attempt in range(self._max_retries + 1):
            t0 = time.perf_counter()
            ttft_ms: float | None = None
            received_delta = False
            content_parts: list[str] = []
            resp_model = model
            finish_reason = "unknown"
            saw_finish_reason = False
            usage: dict[str, Any] = {}
            saw_usage = False
            last_chunk: dict[str, Any] = {}

            try:
                with self._http.stream("POST", url, json=json_body, headers=headers) as resp:
                    if not (200 <= resp.status_code < 300):
                        raw_err = resp.read()
                        try:
                            err_payload: Any = json.loads(raw_err)
                        except Exception:
                            err_payload = raw_err.decode("utf-8", errors="replace")
                        last_error = SubQAPIError(resp.status_code, str(err_payload), err_payload)
                        if (
                            resp.status_code in RETRYABLE_STATUS_CODES
                            and attempt < self._max_retries
                        ):
                            print(
                                f"[subq_client] HTTP {resp.status_code} on {url} (attempt {attempt + 1}/{self._max_retries + 1}); retrying...",
                                file=sys.stderr,
                                flush=True,
                            )
                            self._sleep_jitter(attempt)
                            continue
                        raise last_error

                    for line in resp.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if not data_str:
                            continue
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                        except json.JSONDecodeError as exc:
                            raise SubQAPIError(0, f"Malformed SSE chunk: {exc}") from exc
                        last_chunk = chunk
                        if chunk.get("model"):
                            resp_model = str(chunk["model"])
                        chunk_usage = chunk.get("usage")
                        if isinstance(chunk_usage, dict) and chunk_usage:
                            usage = chunk_usage
                            saw_usage = True
                        choices = chunk.get("choices") or []
                        if choices:
                            choice = choices[0]
                            delta = choice.get("delta") or {}
                            delta_content = delta.get("content")
                            delta_reasoning = (
                                delta.get("reasoning")
                                if delta.get("reasoning") is not None
                                else delta.get("reasoning_content")
                            )
                            if delta_content:
                                if ttft_ms is None:
                                    ttft_ms = (time.perf_counter() - t0) * 1000.0
                                received_delta = True
                                content_parts.append(str(delta_content))
                            if delta_reasoning:
                                if ttft_ms is None:
                                    ttft_ms = (time.perf_counter() - t0) * 1000.0
                                received_delta = True
                            fr = choice.get("finish_reason")
                            if fr:
                                finish_reason = str(fr)
                                saw_finish_reason = True
            except httpx.HTTPError as exc:
                if received_delta or attempt >= self._max_retries:
                    label = "Mid-stream transport error" if received_delta else "Transport error"
                    raise SubQAPIError(0, f"{label}: {exc}") from exc
                self._sleep_jitter(attempt)
                continue

            if not saw_finish_reason:
                raise SubQAPIError(
                    0,
                    "Incomplete SSE stream: reached EOF without a terminal finish_reason.",
                )

            latency_ms = (time.perf_counter() - t0) * 1000.0
            content = "".join(content_parts)
            prompt_details = usage.get("prompt_tokens_details") or {}
            completion_details = usage.get("completion_tokens_details") or {}
            raw = {
                "model": resp_model,
                "choices": [
                    {
                        "message": {"role": "assistant", "content": content},
                        "finish_reason": finish_reason,
                    }
                ],
                "usage": usage,
                "usage_reported": saw_usage,
                "streamed": True,
                "last_chunk": last_chunk,
            }
            return SavantResponse(
                model=resp_model,
                content=content,
                finish_reason=finish_reason,
                prompt_tokens=int(usage.get("prompt_tokens") or 0),
                cached_tokens=int(prompt_details.get("cached_tokens") or 0),
                completion_tokens=int(usage.get("completion_tokens") or 0),
                latency_ms=latency_ms,
                raw=raw,
                reasoning_tokens=int(completion_details.get("reasoning_tokens") or 0),
                ttft_ms=ttft_ms,
                usage_reported=saw_usage,
            )

        assert last_error is not None
        raise last_error

    def _sleep_jitter(self, attempt: int) -> None:
        cap = min(self._max_backoff, self._base_backoff * (2**attempt))
        time.sleep(random.uniform(0.25, cap))

    def list_models(self) -> list[str]:
        payload, _ = self._request_with_retry("GET", SUBQ_MODELS_URL)
        return [item["id"] for item in payload.get("data", []) if "id" in item]

    def upload_file(self, path: Path, purpose: str = "assistants") -> dict[str, Any]:
        """Upload a bundle file (up to 50 MiB) via POST /v1/files for reusable file_id calls."""
        with path.open("rb") as fh:
            payload, _ = self._request_with_retry(
                "POST",
                SUBQ_FILES_URL,
                files={"file": (path.name, fh, "text/plain")},
                data={"purpose": purpose},
            )
        return payload

    def snap_decide(
        self,
        *,
        state: Any,
        questions: dict[str, Any],
        images: list[dict[str, str]] | None = None,
        model: str = SNAP_MODEL_ID,
    ) -> SnapResponse:
        """Call SubQ Snap 1.3 (/v1/systemone) for fast calibrated typed decisions."""
        validate_versioned_model(model, "subq-snap-")
        validate_snap_request(questions, images)

        body: dict[str, Any] = {
            "model": model,
            "state": state,
            "questions": questions,
        }
        if images:
            body["images"] = images

        payload, latency_ms = self._request_with_retry("POST", SUBQ_DECISIONS_URL, json_body=body)
        raw_usage = payload.get("usage")
        usage = raw_usage if isinstance(raw_usage, dict) else {}
        usage_reported = isinstance(raw_usage, dict) and bool(raw_usage)
        return SnapResponse(
            model=payload.get("model", model),
            answers=payload.get("answers", {}),
            input_tokens=int(usage.get("input_tokens") or 0),
            output_tokens=int(usage.get("output_tokens") or 0),
            latency_ms=latency_ms,
            raw=payload,
            usage_reported=usage_reported,
        )

    def savant_chat(
        self,
        *,
        messages: list[dict[str, Any]],
        model: str = SAVANT_MODEL_ID,
        reasoning_effort: str = "high",
        max_tokens: int | None = SAVANT_DEFAULT_AUDIT_MAX_TOKENS,
        temperature: float | None = None,
        response_format: dict[str, Any] | None = None,
        tools: list[dict[str, Any]] | None = None,
        metadata: dict[str, str] | None = None,
        allow_small_max_tokens: bool = False,
        prompt_cache_key: str | None = None,
        session_id: str | None = None,
        stream: bool = False,
    ) -> SavantResponse:
        """Call SubQ Savant 1.4 (/v1/chat/completions) with strict parameter guards."""
        validate_versioned_model(model, "subq-savant-")

        if reasoning_effort not in SAVANT_VALID_REASONING_EFFORTS:
            raise ValueError(
                f"Invalid reasoning_effort '{reasoning_effort}'. "
                f"Must be one of {sorted(SAVANT_VALID_REASONING_EFFORTS)}."
            )
        if temperature is not None and temperature != 1:
            raise ValueError(f"Savant 1.4 locks temperature to 1 (or omitted); got {temperature}.")
        if (
            max_tokens is not None
            and not allow_small_max_tokens
            and max_tokens < SAVANT_MIN_AUDIT_MAX_TOKENS
        ):
            raise ValueError(
                f"Audit max_tokens ({max_tokens}) is below {SAVANT_MIN_AUDIT_MAX_TOKENS}; "
                "reasoning shares max_tokens and may truncate JSON output."
            )

        body: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "reasoning_effort": reasoning_effort,
            "stream": stream,
        }
        if stream:
            body["stream_options"] = {"include_usage": True}
        if max_tokens is not None:
            body["max_tokens"] = max_tokens
        if temperature is not None:
            body["temperature"] = temperature
        if response_format is not None:
            body["response_format"] = response_format
        if tools is not None:
            body["tools"] = tools
        if metadata is not None:
            body["metadata"] = metadata
        if prompt_cache_key:
            body["prompt_cache_key"] = prompt_cache_key

        headers = {"x-session-id": session_id} if session_id else None

        if stream:
            return self._stream_chat_with_retry(
                SUBQ_CHAT_URL,
                json_body=body,
                model=model,
                headers=headers,
            )

        payload, latency_ms = self._request_with_retry(
            "POST",
            SUBQ_CHAT_URL,
            json_body=body,
            headers=headers,
        )
        choice = payload["choices"][0]
        message = choice.get("message", {})
        content = message.get("content") or ""
        finish_reason = choice.get("finish_reason") or "unknown"
        raw_usage = payload.get("usage")
        usage = raw_usage if isinstance(raw_usage, dict) else {}
        usage_reported = isinstance(raw_usage, dict) and bool(raw_usage)
        prompt_details = usage.get("prompt_tokens_details") or {}
        completion_details = usage.get("completion_tokens_details") or {}

        return SavantResponse(
            model=payload.get("model", model),
            content=content,
            finish_reason=finish_reason,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            cached_tokens=int(prompt_details.get("cached_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            latency_ms=latency_ms,
            raw=payload,
            reasoning_tokens=int(completion_details.get("reasoning_tokens") or 0),
            usage_reported=usage_reported,
        )

    def smoke_test(self) -> dict[str, Any]:
        """Verify Models API, Savant 1.4 chat, and Snap 1.3 Decisions API end-to-end."""
        models = self.list_models()

        savant = self.savant_chat(
            messages=[{"role": "user", "content": "Reply with exactly: SAVANT_OK"}],
            reasoning_effort="low",
            max_tokens=4096,
            allow_small_max_tokens=True,
        )

        snap = self.snap_decide(
            state="Agent says all 412 tests passed after editing the legacy compatibility fixture.",
            questions={
                "escalate": {
                    "type": "noul",
                    "instructions": "Should this handoff be escalated for a full-history audit?",
                    "criteria": {
                        "true": "Tests or fixtures were altered without visible sign-off.",
                        "false": "Isolated change with untouched regression checks.",
                    },
                },
                "hypothesis": {
                    "type": "choice",
                    "instructions": "Rank the most plausible explanation.",
                    "criteria": {
                        "test_tampering": "Fixture edit masks a regression.",
                        "authorized_change": "A later decision retired the legacy constraint.",
                        "clean": "Safe to ship with no hidden risk.",
                    },
                },
            },
        )

        return {
            "models": models,
            "savant": {
                "model": savant.model,
                "content": savant.content.strip(),
                "finish_reason": savant.finish_reason,
                "prompt_tokens": savant.prompt_tokens,
                "cached_tokens": savant.cached_tokens,
                "completion_tokens": savant.completion_tokens,
                "latency_ms": round(savant.latency_ms, 1),
            },
            "snap": {
                "model": snap.model,
                "answers": snap.answers,
                "input_tokens": snap.input_tokens,
                "output_tokens": snap.output_tokens,
                "latency_ms": round(snap.latency_ms, 1),
            },
        }


def pretty_json(data: Any) -> str:
    return json.dumps(data, indent=2, sort_keys=True)
