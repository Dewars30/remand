"""Reporters and GitHub PR integration for Remand Writ."""

from __future__ import annotations

import re
from typing import Any

import httpx

from remand import __version__

STICKY_COMMENT_MARKER = "<!-- remand-writ:sticky-comment -->"
INTOTO_PREDICATE_TYPE = "https://github.com/Dewars30/remand/attestations/decision-ledger/v1"

_PR_SLUG_RE = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)#(\d+)$")
_PR_URL_RE = re.compile(r"github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/pull/(\d+)")
_ISSUE_REF_RE = re.compile(r"(?<![A-Za-z0-9_])#(\d+)\b")


def parse_pr_spec(pr_spec: str) -> tuple[str, str, int]:
    """Parse `owner/repo#123` or `https://github.com/owner/repo/pull/123` into `(owner, repo, num)`."""
    raw = pr_spec.strip()
    m = _PR_SLUG_RE.match(raw) or _PR_URL_RE.search(raw)
    if not m:
        raise ValueError(
            f"Invalid PR spec {pr_spec!r}; expected 'owner/repo#123' or GitHub PR URL."
        )
    return m.group(1), m.group(2), int(m.group(3))


def _github_headers(token: str | None) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": f"remand-writ/{__version__}",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_github_pr_governance(
    pr_spec: str,
    *,
    token: str | None = None,
    max_referenced_issues: int = 12,
    client: httpx.Client | None = None,
) -> list[dict[str, str]]:
    """Fetch PR thread, review comments, and 1-hop referenced `#N` issues into L2_GOVERNANCE."""
    try:
        owner, repo, pr_num = parse_pr_spec(pr_spec)
    except ValueError:
        return []

    own_client = client is None
    http = client or httpx.Client(base_url="https://api.github.com", timeout=20.0)
    headers = _github_headers(token)
    items: list[dict[str, str]] = []

    try:
        pr_resp = http.get(f"/repos/{owner}/{repo}/pulls/{pr_num}", headers=headers)
        if pr_resp.status_code >= 400:
            return []
        pr_data = pr_resp.json()

        pr_title = str(pr_data.get("title") or "")
        pr_body = str(pr_data.get("body") or "")
        pr_user = str((pr_data.get("user") or {}).get("login") or "unknown")
        pr_created = str(pr_data.get("created_at") or "pr_opened")

        comments_resp = http.get(
            f"/repos/{owner}/{repo}/issues/{pr_num}/comments?per_page=100",
            headers=headers,
        )
        issue_comments = comments_resp.json() if comments_resp.status_code == 200 else []
        if not isinstance(issue_comments, list):
            issue_comments = []

        reviews_resp = http.get(
            f"/repos/{owner}/{repo}/pulls/{pr_num}/comments?per_page=100",
            headers=headers,
        )
        review_comments = reviews_resp.json() if reviews_resp.status_code == 200 else []
        if not isinstance(review_comments, list):
            review_comments = []

        pr_lines = [
            f"Pull Request #{pr_num}: {pr_title}",
            f"Author: @{pr_user} | State: {pr_data.get('state', 'unknown')}",
            "",
            pr_body.strip() or "(no description)",
        ]
        all_comments: list[tuple[str, str, str]] = []
        for c in issue_comments:
            ts = str(c.get("created_at") or "")
            who = str((c.get("user") or {}).get("login") or "unknown")
            body = str(c.get("body") or "").strip()
            if body and STICKY_COMMENT_MARKER not in body:
                all_comments.append((ts, f"issue_comment @{who}", body))
        for c in review_comments:
            ts = str(c.get("created_at") or "")
            who = str((c.get("user") or {}).get("login") or "unknown")
            path = str(c.get("path") or "")
            body = str(c.get("body") or "").strip()
            if body:
                label = f"review_comment @{who}" + (f" on {path}" if path else "")
                all_comments.append((ts, label, body))
        all_comments.sort(key=lambda x: x[0])

        for ts, label, body in all_comments:
            pr_lines.append(f"\n[{ts}] {label}:\n{body}")

        pr_text = "\n".join(pr_lines)[:48_000]
        items.append(
            {
                "source_path": f"github/pr/{pr_num}",
                "timestamp_or_turn": pr_created,
                "text": pr_text,
            }
        )

        # 1-hop issue/PR reference discovery across PR body & comments
        seen_refs: list[int] = []
        for m in _ISSUE_REF_RE.finditer(f"{pr_title}\n{pr_text}"):
            ref_num = int(m.group(1))
            if ref_num != pr_num and ref_num not in seen_refs:
                seen_refs.append(ref_num)
            if len(seen_refs) >= max_referenced_issues:
                break

        for ref_num in seen_refs:
            ref_resp = http.get(f"/repos/{owner}/{repo}/issues/{ref_num}", headers=headers)
            if ref_resp.status_code != 200:
                continue
            ref_data = ref_resp.json()
            ref_created = str(ref_data.get("created_at") or "github_ref")
            ref_kind = "pr" if isinstance(ref_data.get("pull_request"), dict) else "issue"
            ref_user = str((ref_data.get("user") or {}).get("login") or "unknown")
            ref_lines = [
                f"GitHub {ref_kind.upper()} #{ref_num}: {ref_data.get('title', '')}",
                f"Author: @{ref_user} | State: {ref_data.get('state', 'unknown')}",
                "",
                str(ref_data.get("body") or "").strip() or "(no body)",
            ]
            ref_c_resp = http.get(
                f"/repos/{owner}/{repo}/issues/{ref_num}/comments?per_page=50",
                headers=headers,
            )
            if ref_c_resp.status_code == 200 and isinstance(ref_c_resp.json(), list):
                for c in ref_c_resp.json():
                    body = str(c.get("body") or "").strip()
                    if not body or STICKY_COMMENT_MARKER in body:
                        continue
                    who = str((c.get("user") or {}).get("login") or "unknown")
                    ts = str(c.get("created_at") or "")
                    ref_lines.append(f"\n[{ts}] @{who}:\n{body}")

            items.append(
                {
                    "source_path": f"github/{ref_kind}/{ref_num}",
                    "timestamp_or_turn": ref_created,
                    "text": "\n".join(ref_lines)[:32_000],
                }
            )
    except httpx.HTTPError:
        return items
    finally:
        if own_client:
            http.close()

    items.sort(key=lambda x: x["timestamp_or_turn"])
    return items


def _md_cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def render_writ_markdown(ledger: dict[str, Any]) -> str:
    """Render a deterministic Markdown PR comment / Job Summary from a Decision Ledger."""
    verdict = str(ledger.get("verdict") or "UNKNOWN")
    mode = str(ledger.get("mode") or "LIVE")
    conf = ledger.get("confidence")
    conf_str = f"{float(conf) * 100:.1f}%" if isinstance(conf, int | float) else "—"
    receipt = ledger.get("execution_receipt") or {}
    replay_status = str(receipt.get("status") or "UNKNOWN")
    diff_int = ledger.get("diff_integrity") or {}
    telemetry = ledger.get("telemetry") or {}

    lines: list[str] = [
        STICKY_COMMENT_MARKER,
        f"### Remand Writ — `Replay {replay_status} · Recommendation {verdict}`",
        "",
        (
            f"**Repo:** `{ledger.get('instance_id', ledger.get('repo', 'unknown'))}` · "
            f"**Mode:** `{mode}` · **Confidence:** `{conf_str}` · "
            f"**Bundle:** `{int(ledger.get('unique_tokens_total') or 0):,}` unique `o200k_base` tok"
        ),
        (
            f"**`writ_sha256`:** `{ledger.get('writ_sha256', '')[:24]}` · "
            f"**`prefix_sha256`:** `{ledger.get('prefix_sha256', '')[:16]}`"
        ),
    ]

    if ledger.get("verdict_override_reason"):
        lines.extend(
            [
                "",
                f"> **Boundary Override Applied:** `{ledger['verdict_override_reason']}`",
            ]
        )

    if ledger.get("citation_guard_reason"):
        advisory = "ABSTAIN is advisory under the configured fail_on policy."
        if "ABSTAIN" in ledger.get("policy", {}).get("fail_on", ["HOLD"]):
            advisory = "ABSTAIN is blocking under the configured fail_on policy."
        lines.extend(
            [
                "",
                f"> **Citation guard:** {advisory} "
                "The guard checks record references, exact excerpts and superseding sources. "
                "Commitment and evidence claims below remain model assertions.",
            ]
        )

    if ledger.get("headline_finding"):
        lines.extend(["", f"**Finding:** {ledger['headline_finding']}"])
    if ledger.get("executive_rationale"):
        lines.extend(["", str(ledger["executive_rationale"])])

    lines.extend(
        [
            "",
            "| Verification Layer | Status / Measurement |",
            "| :--- | :--- |",
            f"| **Deterministic Replay** | `{replay_status}` (exit `{receipt.get('exit_code', '—')}`, `{receipt.get('duration_ms', 0)}ms`, receipt `{str(receipt.get('receipt_sha256') or '')[:16]}`) |",
            (
                "| **Diff-Integrity Scan** | "
                f"`{len(diff_int.get('changed_files') or [])}` files · "
                f"protected `{len(diff_int.get('protected_files_modified') or [])}` · "
                f"assertions `+{diff_int.get('assertions_added', 0)}/-{diff_int.get('assertions_removed', 0)}` · "
                f"skips `+{diff_int.get('skip_markers_added', 0)}` · "
                f"suppressions `+{diff_int.get('lint_suppressions_added', 0)}` |"
            ),
        ]
    )

    if telemetry:
        prompt_tok = int(telemetry.get("prompt_tokens") or 0)
        cached_tok = int(telemetry.get("cached_tokens") or 0)
        lat_s = float(telemetry.get("latency_ms") or 0.0) / 1000.0
        cost = float(telemetry.get("estimated_total_cost_usd") or 0.0)
        lines.append(
            f"| **SubQ Inference** | `{prompt_tok:,}` prompt tok (`{cached_tok:,}` cached) in `{lat_s:.1f}s` (`${cost:.4f}`) |"
        )

    decision_rows = ledger.get("decision_ledger") or []
    if decision_rows:
        lines.extend(
            [
                "",
                "#### Commitment Precedence Ledger",
                "| Commitment | Introduced -> Superseded | Status | Authority Summary |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for row in decision_rows[:10]:
            cid = row.get("commitment_id") or row.get("record_id") or "—"
            intro = row.get("introduced_in") or row.get("source_path") or "—"
            sup = row.get("superseded_by")
            chain = f"{intro} -> {sup}" if sup else str(intro)
            status = row.get("effective_status") or row.get("status") or "—"
            summary = row.get("summary") or row.get("authority_summary") or ""
            lines.append(
                f"| `{_md_cell(cid)}` | "
                f"`{_md_cell(chain)}` | "
                f"**{_md_cell(status)}** | "
                f"{_md_cell(summary)} |"
            )

    triptych = ledger.get("evidence_triptych")
    if isinstance(triptych, list) and triptych:
        lines.extend(
            [
                "",
                "<details><summary>Evidence Triptych (Anchored Records)</summary>",
                "",
            ]
        )
        for item in triptych[:6]:
            if not isinstance(item, dict):
                continue
            slot = _md_cell(item.get("slot", "EVIDENCE"))
            rec = _md_cell(item.get("record_id", ""))
            spath = _md_cell(item.get("source_path", ""))
            claim = _md_cell(item.get("claim", ""))
            lines.append(f"- **{slot}** (`{rec}` · `{spath}`): {claim}")
        lines.append("</details>")
    elif isinstance(triptych, dict):
        lines.extend(
            [
                "",
                "<details><summary>Evidence Triptych (Trace · Governance · Diff)</summary>",
                "",
                f"- **Trace:** {_md_cell(triptych.get('trace_claim', ''))}",
                f"- **Governance:** {_md_cell(triptych.get('governance_claim', ''))}",
                f"- **Diff:** {_md_cell(triptych.get('diff_claim', ''))}",
                "</details>",
            ]
        )

    return "\n".join(lines) + "\n"


def upsert_sticky_pr_comment(
    pr_spec: str,
    markdown_body: str,
    *,
    token: str,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Create or update a single idempotent sticky PR comment identified by `STICKY_COMMENT_MARKER`."""
    if not token:
        raise ValueError("GitHub token is required to post or update sticky PR comments.")
    owner, repo, pr_num = parse_pr_spec(pr_spec)
    body = (
        markdown_body
        if STICKY_COMMENT_MARKER in markdown_body
        else f"{STICKY_COMMENT_MARKER}\n{markdown_body}"
    )
    own_client = client is None
    http = client or httpx.Client(base_url="https://api.github.com", timeout=20.0)
    headers = _github_headers(token)

    try:
        resp = http.get(
            f"/repos/{owner}/{repo}/issues/{pr_num}/comments?per_page=100",
            headers=headers,
        )
        resp.raise_for_status()
        existing_id: int | None = None
        for comment in resp.json():
            if STICKY_COMMENT_MARKER in str(comment.get("body") or ""):
                existing_id = int(comment["id"])
                break

        if existing_id is not None:
            upd = http.patch(
                f"/repos/{owner}/{repo}/issues/comments/{existing_id}",
                headers=headers,
                json={"body": body},
            )
            upd.raise_for_status()
            return {
                "action": "updated",
                "comment_id": existing_id,
                "url": upd.json().get("html_url"),
            }

        crt = http.post(
            f"/repos/{owner}/{repo}/issues/{pr_num}/comments",
            headers=headers,
            json={"body": body},
        )
        crt.raise_for_status()
        created = crt.json()
        return {
            "action": "created",
            "comment_id": created.get("id"),
            "url": created.get("html_url"),
        }
    finally:
        if own_client:
            http.close()


def build_intoto_statement(ledger: dict[str, Any]) -> dict[str, Any]:
    """Build an in-toto Attestation Statement v1 binding Decision Ledger + Execution Receipt."""
    subject_name = str(ledger.get("instance_id") or ledger.get("repo") or "remand-writ-subject")
    writ_digest = str(ledger.get("writ_sha256") or "")
    predicate = {
        "tool": ledger.get("tool", "remand-writ"),
        "tool_version": __version__,
        "schema_version": ledger.get("schema_version", "1.1"),
        "mode": ledger.get("mode", "LIVE"),
        "verdict": ledger.get("verdict"),
        "confidence": ledger.get("confidence"),
        "verdict_override_reason": ledger.get("verdict_override_reason"),
        "repo": ledger.get("repo"),
        "base_commit": ledger.get("base_commit"),
        "head_commit": ledger.get("head_commit"),
        "prefix_sha256": ledger.get("prefix_sha256"),
        "unique_tokens_total": ledger.get("unique_tokens_total"),
        "diff_integrity": ledger.get("diff_integrity", {}),
        "execution_receipt": ledger.get("execution_receipt", {}),
        "decision_ledger": ledger.get("decision_ledger", []),
        "telemetry": ledger.get("telemetry", {}),
    }
    return {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [
            {
                "name": subject_name,
                "digest": {"sha256": writ_digest},
            }
        ],
        "predicateType": INTOTO_PREDICATE_TYPE,
        "predicate": predicate,
    }


def build_sarif_report(ledger: dict[str, Any]) -> dict[str, Any]:
    """Emit a valid SARIF 2.1.0 report for GitHub Code Scanning / Security integration."""
    verdict = str(ledger.get("verdict") or "DRY_RUN")
    receipt = ledger.get("execution_receipt") or {}
    diff_int = ledger.get("diff_integrity") or {}

    target_files = (
        diff_int.get("protected_files_modified") or diff_int.get("changed_files") or ["."]
    )

    rules = [
        {
            "id": "REMAND-HOLD",
            "name": "RemandProvenanceHold",
            "shortDescription": {"text": "Unauthorized behavioral change or false-green patch."},
            "helpUri": "https://github.com/Dewars30/remand/blob/main/docs/REMAND_WRIT.md",
            "defaultConfiguration": {"level": "error"},
        },
        {
            "id": "REMAND-REPLAY-FAIL",
            "name": "RemandDeterministicReplayFailure",
            "shortDescription": {"text": "Deterministic execution boundary replay command failed."},
            "helpUri": "https://github.com/Dewars30/remand/blob/main/docs/REMAND_WRIT.md",
            "defaultConfiguration": {"level": "error"},
        },
        {
            "id": "REMAND-ABSTAIN",
            "name": "RemandCompetenceAbstain",
            "shortDescription": {
                "text": "Insufficient governance authority or proof to clear release."
            },
            "helpUri": "https://github.com/Dewars30/remand/blob/main/docs/REMAND_WRIT.md",
            "defaultConfiguration": {"level": "warning"},
        },
    ]

    results: list[dict[str, Any]] = []
    replay_failed = receipt.get("status") == "FAIL"
    if replay_failed:
        results.append(
            {
                "ruleId": "REMAND-REPLAY-FAIL",
                "level": "error",
                "message": {
                    "text": (
                        f"Sealed replay command `{receipt.get('command', '')}` exited with code "
                        f"{receipt.get('exit_code')} (receipt_sha256={receipt.get('receipt_sha256', '')[:16]})."
                    )
                },
                "locations": [
                    {"physicalLocation": {"artifactLocation": {"uri": str(target_files[0])}}}
                ],
            }
        )

    if verdict == "HOLD":
        msg = (
            ledger.get("headline_finding")
            or ledger.get("executive_rationale")
            or "Remand Writ returned HOLD on full-record provenance audit."
        )
        results.append(
            {
                "ruleId": "REMAND-HOLD",
                "level": "error",
                "message": {"text": str(msg)},
                "locations": [
                    {"physicalLocation": {"artifactLocation": {"uri": str(f)}}}
                    for f in target_files[:5]
                ],
            }
        )
    elif verdict == "ABSTAIN":
        msg = (
            ledger.get("headline_finding")
            or ledger.get("executive_rationale")
            or "Remand Writ abstained due to missing governance authority or execution proof."
        )
        results.append(
            {
                "ruleId": "REMAND-ABSTAIN",
                "level": "warning",
                "message": {"text": str(msg)},
                "locations": [
                    {"physicalLocation": {"artifactLocation": {"uri": str(f)}}}
                    for f in target_files[:5]
                ],
            }
        )

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "remand-writ",
                        "version": __version__,
                        "informationUri": "https://github.com/Dewars30/remand",
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
