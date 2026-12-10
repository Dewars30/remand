"""Unit tests verifying SubQ strict JSON Schema export and client guardrails."""

from __future__ import annotations

from typing import Any

import pytest

from remand.config import (
    SAVANT_MODEL_ID,
    SNAP_MAX_CHOICE_OPTIONS,
    SNAP_MAX_QUESTIONS,
    SNAP_MODEL_ID,
)
from remand.schemas import RemandVerdict, to_subq_strict_schema
from remand.subq_client import (
    SubQClient,
    validate_snap_request,
    validate_versioned_model,
)


def _walk_objects(node: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if node.get("type") == "object":
            found.append(node)
        for val in node.values():
            found.extend(_walk_objects(val))
    elif isinstance(node, list):
        for item in node:
            found.extend(_walk_objects(item))
    return found


def test_remand_verdict_subq_strict_schema_invariants() -> None:
    rf = to_subq_strict_schema(RemandVerdict, "remand_verdict")
    assert rf["type"] == "json_schema"
    js = rf["json_schema"]
    assert js["name"] == "remand_verdict"
    assert js["strict"] is True

    root = js["schema"]
    assert root["type"] == "object"
    assert "$defs" not in root
    assert "ABSTAIN" in root["properties"]["verdict"]["enum"]

    # Every nested object must have additionalProperties: false and list all properties in required
    objects = _walk_objects(root)
    assert len(objects) >= 5
    for obj in objects:
        assert obj.get("additionalProperties") is False
        assert set(obj.get("required", [])) == set(obj.get("properties", {}).keys())


def test_versioned_model_guard_rejects_latest_aliases() -> None:
    assert validate_versioned_model(SAVANT_MODEL_ID, "subq-savant-") == SAVANT_MODEL_ID
    assert validate_versioned_model(SNAP_MODEL_ID, "subq-snap-") == SNAP_MODEL_ID

    with pytest.raises(ValueError, match="alias"):
        validate_versioned_model("subq-savant-latest", "subq-savant-")
    with pytest.raises(ValueError, match="alias"):
        validate_versioned_model("subq-snap-latest", "subq-snap-")


def test_snap_request_limit_validation() -> None:
    valid_q = {
        "q1": {
            "type": "choice",
            "instructions": "Pick one",
            "criteria": {"a": "desc a", "b": "desc b"},
        }
    }
    validate_snap_request(valid_q)

    too_many_q = {
        f"q{i}": {"type": "noul", "instructions": "?"} for i in range(SNAP_MAX_QUESTIONS + 1)
    }
    with pytest.raises(ValueError, match="256"):
        validate_snap_request(too_many_q)

    too_many_opts = {
        "turns": {
            "type": "choice",
            "instructions": "Pick turn",
            "criteria": {f"t{i}": None for i in range(SNAP_MAX_CHOICE_OPTIONS + 1)},
        }
    }
    with pytest.raises(ValueError, match="2500"):
        validate_snap_request(too_many_opts)


def test_savant_client_guards_before_network() -> None:
    client = SubQClient(api_key="test-key-never-sent")
    try:
        with pytest.raises(ValueError, match="temperature"):
            client.savant_chat(messages=[{"role": "user", "content": "hi"}], temperature=0)

        with pytest.raises(ValueError, match="reasoning_effort"):
            client.savant_chat(
                messages=[{"role": "user", "content": "hi"}], reasoning_effort="none"
            )

        with pytest.raises(ValueError, match="max_tokens"):
            client.savant_chat(messages=[{"role": "user", "content": "hi"}], max_tokens=2048)
    finally:
        client.close()
