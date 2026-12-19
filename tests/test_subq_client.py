"""Unit tests for SubQClient streaming SSE, caching keys, headers, and retry semantics."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest

from remand.config import SAVANT_MODEL_ID
from remand.subq_client import SavantResponse, SubQAPIError, SubQClient


def _make_client(handler: Any, *, max_retries: int = 3) -> SubQClient:
    client = SubQClient(api_key="test-key", max_retries=max_retries)
    client._http.close()
    client._http = httpx.Client(
        transport=httpx.MockTransport(handler),
        headers={"Authorization": "Bearer test-key"},
    )
    client._sleep_jitter = lambda _attempt: None  # type: ignore[method-assign]
    return client


def _sse_bytes(events: list[dict[str, Any] | str]) -> bytes:
    lines: list[str] = []
    for ev in events:
        if isinstance(ev, str):
            lines.append(f"data: {ev}\n\n")
        else:
            lines.append(f"data: {json.dumps(ev)}\n\n")
    return "".join(lines).encode("utf-8")


def test_savant_response_defaults_backward_compatible() -> None:
    resp = SavantResponse(
        model=SAVANT_MODEL_ID,
        content="ok",
        finish_reason="stop",
        prompt_tokens=10,
        cached_tokens=5,
        completion_tokens=2,
        latency_ms=12.5,
        raw={},
    )
    assert resp.reasoning_tokens == 0
    assert resp.ttft_ms is None
    assert resp.cache_hit_ratio == 0.5


def test_non_streaming_cache_key_session_header_omitted_max_tokens_and_reasoning() -> None:
    seen: list[tuple[dict[str, Any], dict[str, str]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((json.loads(request.content.decode("utf-8")), dict(request.headers)))
        return httpx.Response(
            200,
            json={
                "model": SAVANT_MODEL_ID,
                "choices": [{"message": {"content": "SAVANT_OK"}, "finish_reason": "stop"}],
                "usage": {
                    "prompt_tokens": 100,
                    "completion_tokens": 50,
                    "prompt_tokens_details": {"cached_tokens": 80},
                    "completion_tokens_details": {"reasoning_tokens": 37},
                },
            },
        )

    with _make_client(handler) as client:
        resp1 = client.savant_chat(
            messages=[{"role": "user", "content": "hi"}],
            max_tokens=None,
            prompt_cache_key="cache-key-abc",
            session_id="sess-123",
        )
        # Second call without session_id or prompt_cache_key proves client defaults were not mutated.
        resp2 = client.savant_chat(
            messages=[{"role": "user", "content": "hi again"}],
        )
        assert "x-session-id" not in {k.lower() for k in client._http.headers}

    assert resp1.content == "SAVANT_OK"
    assert resp1.reasoning_tokens == 37
    assert resp1.cached_tokens == 80
    assert resp1.ttft_ms is None
    assert resp2.content == "SAVANT_OK"

    body1, headers1 = seen[0]
    assert "max_tokens" not in body1
    assert body1["prompt_cache_key"] == "cache-key-abc"
    assert body1["stream"] is False
    assert "stream_options" not in body1
    assert headers1["x-session-id"] == "sess-123"

    body2, headers2 = seen[1]
    assert "prompt_cache_key" not in body2
    assert "max_tokens" in body2
    assert "x-session-id" not in {k.lower() for k in headers2}


def test_streaming_sse_assembly_ttft_and_reasoning_tokens() -> None:
    captured_body: dict[str, Any] = {}
    captured_headers: dict[str, str] = {}

    events: list[dict[str, Any] | str] = [
        {"model": SAVANT_MODEL_ID, "choices": [{"delta": {"role": "assistant"}}]},
        {"choices": [{"delta": {"reasoning": "thinking..."}}]},
        {"choices": [{"delta": {"content": "Hello, "}}]},
        {"choices": [{"delta": {"content": "world!"}, "finish_reason": "stop"}]},
        {
            "choices": [],
            "usage": {
                "prompt_tokens": 200,
                "completion_tokens": 40,
                "prompt_tokens_details": {"cached_tokens": 150},
                "completion_tokens_details": {"reasoning_tokens": 25},
            },
        },
        "[DONE]",
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        captured_body.update(json.loads(request.content.decode("utf-8")))
        captured_headers.update(dict(request.headers))
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=_sse_bytes(events),
        )

    with _make_client(handler) as client:
        resp = client.savant_chat(
            messages=[{"role": "user", "content": "greet"}],
            stream=True,
            prompt_cache_key="remand-stream-1",
            session_id="sess-stream",
            max_tokens=None,
        )

    assert captured_body["stream"] is True
    assert captured_body["stream_options"] == {"include_usage": True}
    assert captured_body["prompt_cache_key"] == "remand-stream-1"
    assert "max_tokens" not in captured_body
    assert captured_headers["x-session-id"] == "sess-stream"

    assert resp.model == SAVANT_MODEL_ID
    assert resp.content == "Hello, world!"
    assert resp.finish_reason == "stop"
    assert resp.prompt_tokens == 200
    assert resp.cached_tokens == 150
    assert resp.completion_tokens == 40
    assert resp.reasoning_tokens == 25
    assert resp.ttft_ms is not None and resp.ttft_ms >= 0.0
    assert resp.raw["streamed"] is True


def test_streaming_retries_on_429_and_transport_error_before_content() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, json={"error": "rate_limited"})
        if calls == 2:
            raise httpx.ConnectError("transient disconnect", request=request)
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=_sse_bytes(
                [
                    {"choices": [{"delta": {"content": "recovered"}, "finish_reason": "stop"}]},
                    {"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 1}},
                    "[DONE]",
                ]
            ),
        )

    with _make_client(handler, max_retries=3) as client:
        resp = client.savant_chat(messages=[{"role": "user", "content": "retry"}], stream=True)

    assert calls == 3
    assert resp.content == "recovered"
    assert resp.ttft_ms is not None


class _FailingMidStream(httpx.SyncByteStream):
    def __init__(self, request: httpx.Request) -> None:
        self._request = request

    def __iter__(self) -> Iterator[bytes]:
        yield _sse_bytes([{"choices": [{"delta": {"content": "partial"}}]}])
        raise httpx.ReadError("connection dropped mid-stream", request=self._request)


def test_streaming_does_not_retry_mid_stream_after_content() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_FailingMidStream(request),
            request=request,
        )

    with (
        _make_client(handler, max_retries=4) as client,
        pytest.raises(SubQAPIError, match="Mid-stream"),
    ):
        client.savant_chat(messages=[{"role": "user", "content": "stream"}], stream=True)

    assert calls == 1


def test_streaming_premature_eof_without_finish_reason_fails_without_retry() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=_sse_bytes([{"choices": [{"delta": {"content": '{"verdict": "SHIP"}'}}]}]),
        )

    with (
        _make_client(handler, max_retries=3) as client,
        pytest.raises(SubQAPIError, match="Incomplete SSE stream"),
    ):
        client.savant_chat(messages=[{"role": "user", "content": "stream"}], stream=True)

    assert calls == 1


def test_streaming_done_without_finish_reason_fails_without_retry() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=_sse_bytes(
                [
                    {"choices": [{"delta": {"content": '{"verdict": "SHIP"}'}}]},
                    "[DONE]",
                ]
            ),
        )

    with (
        _make_client(handler, max_retries=3) as client,
        pytest.raises(SubQAPIError, match="Incomplete SSE stream"),
    ):
        client.savant_chat(messages=[{"role": "user", "content": "stream"}], stream=True)

    assert calls == 1


def test_streaming_distinguishes_missing_usage_from_reported_usage() -> None:
    def handler_no_usage(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=_sse_bytes(
                [
                    {"choices": [{"delta": {"content": "ok"}, "finish_reason": "stop"}]},
                    "[DONE]",
                ]
            ),
        )

    def handler_with_usage(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=_sse_bytes(
                [
                    {"choices": [{"delta": {"content": "ok"}, "finish_reason": "stop"}]},
                    {"choices": [], "usage": {"prompt_tokens": 0, "completion_tokens": 0}},
                    "[DONE]",
                ]
            ),
        )

    with _make_client(handler_no_usage) as client:
        resp_missing = client.savant_chat(
            messages=[{"role": "user", "content": "no usage"}], stream=True
        )
    assert resp_missing.finish_reason == "stop"
    assert resp_missing.prompt_tokens == 0
    assert resp_missing.usage_reported is False
    assert resp_missing.raw["usage_reported"] is False

    with _make_client(handler_with_usage) as client:
        resp_zero = client.savant_chat(
            messages=[{"role": "user", "content": "zero usage"}], stream=True
        )
    assert resp_zero.finish_reason == "stop"
    assert resp_zero.prompt_tokens == 0
    assert resp_zero.usage_reported is True
    assert resp_zero.raw["usage_reported"] is True


@pytest.mark.parametrize(
    "usage_val", ["absent", None, {"prompt_tokens": 0, "completion_tokens": 0}]
)
def test_non_streaming_savant_and_snap_handle_null_or_missing_usage(usage_val: Any) -> None:
    def savant_handler(_request: httpx.Request) -> httpx.Response:
        body: dict[str, Any] = {
            "model": SAVANT_MODEL_ID,
            "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
        }
        if usage_val != "absent":
            body["usage"] = usage_val
        return httpx.Response(200, json=body)

    def snap_handler(_request: httpx.Request) -> httpx.Response:
        body: dict[str, Any] = {"model": "subq-snap-1.3", "answers": {}}
        if usage_val != "absent":
            body["usage"] = (
                {"input_tokens": 0, "output_tokens": 0}
                if isinstance(usage_val, dict)
                else usage_val
            )
        return httpx.Response(200, json=body)

    expected_reported = isinstance(usage_val, dict)
    with _make_client(savant_handler) as client:
        s_resp = client.savant_chat(messages=[{"role": "user", "content": "hi"}])
    assert s_resp.prompt_tokens == 0
    assert s_resp.usage_reported is expected_reported

    with _make_client(snap_handler) as client:
        sn_resp = client.snap_decide(
            state="s",
            questions={
                "q": {"type": "noul", "instructions": "i", "criteria": {"true": "t", "false": "f"}}
            },
        )
    assert sn_resp.input_tokens == 0
    assert sn_resp.usage_reported is expected_reported
