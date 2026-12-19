"""Offline verifier for the Part 7 public evidence capsule (pure stdlib).

Checks:
1. Every file listed in capsule_manifest.json matches its exact SHA-256.
2. ledger_public.jsonl contains 38 ok rows (28 Savant, 10 Snap, 0 errors),
   peak prompt_tokens == 4,019,172, 3 warm calls with 4,018,560 cached tokens,
   and recomputed hypothetical post-free list cost matches $1.7242 within $0.001.
3. checks_data.json summary numbers match the ledger and expected capsule totals
   (B2 5/7 vs 6/6 disjoint seams, L3 81/81 precision and 81/92 = 88.0% recall,
   B1 10 PRs / 3 HOLD / 7 SHIP / 2 confirmed probes, B3 48/57 vs 3/57).
4. s6_uds_replay.jsonl records the exact two HTTP/1.0 outputs.
5. Zero secret-shaped tokens or local /Users/ paths exist across capsule files.

Scope: verifies committed public capsule hashes, ledger arithmetic, and replay
outputs offline; does not re-call provider APIs or establish third-party
timestamping.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAPSULE_DIR = ROOT / "data/public/analysis/prereg/prereg7-dec18"
MANIFEST_PATH = CAPSULE_DIR / "capsule_manifest.json"

SAVANT_IN_PER_M = 0.10
SAVANT_CACHED_PER_M = 0.01
SAVANT_OUT_PER_M = 0.50
SNAP_IN_PER_M = 0.04

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("subq_key", re.compile(r"subq_[A-Za-z0-9]")),
    ("ghp_token", re.compile(r"ghp_[A-Za-z0-9]")),
    ("github_pat", re.compile(r"github_pat_")),
    ("sk_key", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("bearer_token", re.compile(r"Bearer [A-Za-z0-9]")),
    ("local_users_path", re.compile(r"/Users/[A-Za-z0-9_.-]+/")),
)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _call_list_cost(row: dict[str, object]) -> float:
    model = str(row.get("model", ""))
    pt = int(row.get("prompt_tokens") or 0)
    ct = int(row.get("cached_tokens") or 0)
    ot = int(row.get("completion_tokens") or 0)
    if model.startswith("subq-savant-"):
        uncached = max(0, pt - ct)
        return (
            uncached * SAVANT_IN_PER_M + ct * SAVANT_CACHED_PER_M + ot * SAVANT_OUT_PER_M
        ) / 1_000_000.0
    if model.startswith("subq-snap-"):
        return (pt * SNAP_IN_PER_M) / 1_000_000.0
    return 0.0


def main() -> int:
    checks: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        checks.append((name, ok, detail))

    if not MANIFEST_PATH.is_file():
        print(f"[FAIL] capsule_manifest missing: {MANIFEST_PATH}")
        return 1

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    files = manifest.get("files", {})
    expected = manifest.get("expected_totals", {})
    required_files = {
        str((CAPSULE_DIR / name).relative_to(ROOT))
        for name in (
            "checks_data.json",
            "ledger_public.jsonl",
            "l3_path_overlap.json",
            "s6_uds_replay.py",
            "s6_uds_replay.jsonl",
            "Dockerfile.s6",
            "retrieval_coverage.json",
            "s6_url_gate.py",
        )
    } | {"experiments/PREREG_part7.md"}
    if set(files) != required_files:
        print("[FAIL] capsule_hashes: manifest does not enumerate the exact required files")
        return 1

    # 1. File SHA-256 verification
    hash_errors: list[str] = []
    for rel, want_sha in sorted(files.items()):
        p = ROOT / rel
        if not p.is_file():
            hash_errors.append(f"missing {rel}")
            continue
        got_sha = _sha256_file(p)
        if got_sha != want_sha:
            hash_errors.append(f"{rel}: got {got_sha[:12]} want {want_sha[:12]}")
    record(
        "capsule_hashes",
        not hash_errors,
        "; ".join(hash_errors) if hash_errors else f"{len(files)}/{len(files)} SHA-256 exact match",
    )

    if hash_errors:
        print(f"[FAIL] capsule_hashes: {'; '.join(hash_errors)}")
        return 1

    # 2. Public ledger arithmetic
    ledger_path = CAPSULE_DIR / "ledger_public.jsonl"
    rows = [
        json.loads(line)
        for line in ledger_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    savant_rows = [r for r in rows if str(r.get("model", "")).startswith("subq-savant-")]
    snap_rows = [r for r in rows if str(r.get("model", "")).startswith("subq-snap-")]
    err_rows = [r for r in rows if r.get("status") != "ok" or r.get("error") is not None]
    peak_prompt = max((int(r.get("prompt_tokens") or 0) for r in rows), default=0)
    warm_cached = [
        r for r in savant_rows if int(r.get("cached_tokens") or 0) == expected["warm_cached_tokens"]
    ]
    list_cost = sum(_call_list_cost(r) for r in rows)

    ledger_ok = (
        len(rows) == expected["total_calls"]
        and len(savant_rows) == expected["savant_calls"]
        and len(snap_rows) == expected["snap_calls"]
        and len(err_rows) == expected["error_calls"]
        and peak_prompt == expected["peak_prompt_tokens"]
        and len(warm_cached) == expected["warm_cache_calls"]
        and abs(list_cost - expected["hypothetical_list_cost_usd"]) <= 0.001
    )
    record(
        "ledger_public",
        ledger_ok,
        (
            f"calls={len(rows)} ({len(savant_rows)} savant, {len(snap_rows)} snap, "
            f"{len(err_rows)} err), peak={peak_prompt:,}, warm_cached={len(warm_cached)}x"
            f"{expected['warm_cached_tokens']:,}, list_cost=${list_cost:.4f}"
        ),
    )

    # 3. checks_data.json consistency
    data = json.loads((CAPSULE_DIR / "checks_data.json").read_text(encoding="utf-8"))
    b1 = data["b1"]
    b2 = data["b2"]
    b3 = data["b3"]

    ledger_by_id = {r["cell_id"]: r for r in rows}
    calls = {c["label"]: c for c in b2["calls"]}
    if (
        len(ledger_by_id) != len(rows)
        or len(calls) != len(b2["calls"])
        or set(calls) != {key for key in ledger_by_id if key.startswith("b2_")}
        or any(
            call[field] != ledger_by_id[key][field]
            for key, call in calls.items()
            for field in ("prompt_tokens", "cached_tokens", "completion_tokens", "reasoning_tokens")
        )
    ):
        print("[FAIL] ledger_public: displayed B2 calls differ from ledger")
        return 1

    full_seams = b2.get("seam_findings", [])
    bm25_seams = b2.get("bm25_seam_findings", [])
    full_conf = sum(1 for s in full_seams if s.get("probe_status") == "CONFIRMED_PROBE")
    bm25_conf = sum(1 for s in bm25_seams if s.get("probe_status") == "CONFIRMED_PROBE")
    full_pairs = {tuple(sorted((s["file_a"], s["file_b"]))) for s in full_seams}
    bm25_pairs = {tuple(sorted((s["file_a"], s["file_b"]))) for s in bm25_seams}
    pair_overlap = full_pairs & bm25_pairs
    seams_ok = (
        not pair_overlap
        and len(full_seams) == expected["b2_full_seams_total"]
        and full_conf == expected["b2_full_seams_confirmed"]
        and len(bm25_seams) == expected["b2_bm25_seams_total"]
        and bm25_conf == expected["b2_bm25_seams_confirmed"]
    )
    record(
        "b2_seams",
        seams_ok,
        f"full={full_conf}/{len(full_seams)} confirmed, "
        f"bm25={bm25_conf}/{len(bm25_seams)} confirmed, "
        f"shared file pairs={len(pair_overlap)}",
    )

    # Compute exact L3 overlap, precision, recall, and F1 from l3_path_overlap.json
    ov_path = CAPSULE_DIR / "l3_path_overlap.json"
    ov_doc = json.loads(ov_path.read_text(encoding="utf-8"))
    ov_queries = {q["id"]: q for q in ov_doc["queries"]}
    l3 = b2.get("level3_counts", [])
    totals_calc: Counter[str] = Counter()
    ui_overlap = b2["level3_overlap"]
    ui_queries = {q["id"]: q for q in ui_overlap["queries"]}
    l3_ids = {q["id"] for q in l3}
    l3_f1_ok = len(l3) == len(l3_ids) == len(ov_doc["queries"]) == len(
        ui_overlap["queries"]
    ) == 3 and l3_ids == set(ov_queries) == set(ui_queries)
    bm25_prompts = []
    l3_full_tp = 0
    l3_full_ret = 0
    l3_bm_tp = 0
    l3_bm_ret = 0
    l3_oracle = 0
    for q in l3:
        oq = ov_queries.get(q["id"])
        if not oq:
            l3_f1_ok = False
            continue
        t_set = set(oq["ast_oracle_files"])
        f_set = set(oq["savant_4m_files"])
        b_set = set(oq["bm25_256k_files"])
        overlap = {
            "shared": len(f_set & b_set & t_set),
            "full_only": len((f_set - b_set) & t_set),
            "retrieval_only": len((b_set - f_set) & t_set),
            "missed_by_both": len(t_set - (f_set | b_set)),
            "full_fp": len(f_set - t_set),
            "retrieval_fp": len(b_set - t_set),
        }
        prompt = ledger_by_id[f"b2_bm25_l3_{q['id'].removeprefix('L3-')}"]["prompt_tokens"]
        bm25_prompts.append(prompt)
        if (
            oq["overlap"] != overlap
            or oq["symbol"] != q["symbol"]
            or oq["bm25_256k_prompt_tokens"] != prompt
            or ui_queries.get(q["id"])
            != {
                "id": q["id"],
                "symbol": q["symbol"],
                **overlap,
                "bm25_256k_prompt_tokens": prompt,
            }
            or q["savant_4m_abs_err"] != abs(len(f_set) - len(t_set))
            or q["bm25_256k_abs_err"] != abs(len(b_set) - len(t_set))
            or any(
                len(oq[key]) != len(set(oq[key]))
                for key in ("ast_oracle_files", "savant_4m_files", "bm25_256k_files")
            )
        ):
            l3_f1_ok = False
        totals_calc.update(overlap)

        f_tp = len(f_set & t_set)
        b_tp = len(b_set & t_set)
        l3_full_tp += f_tp
        l3_full_ret += len(f_set)
        l3_bm_tp += b_tp
        l3_bm_ret += len(b_set)
        l3_oracle += len(t_set)

        f_f1 = (2.0 * f_tp) / (len(t_set) + len(f_set)) if (t_set or f_set) else 0.0
        b_f1 = (2.0 * b_tp) / (len(t_set) + len(b_set)) if (t_set or b_set) else 0.0
        if (
            abs(float(q["savant_4m_file_f1"]) - f_f1) > 0.001
            or abs(float(q["bm25_256k_file_f1"]) - b_f1) > 0.001
            or len(f_set) != int(q["savant_4m_count"])
            or len(b_set) != int(q["bm25_256k_count"])
            or len(t_set) != int(q["ast_oracle_count"])
        ):
            l3_f1_ok = False
    recall_pct = (100.0 * l3_full_tp / l3_oracle) if l3_oracle else 0.0
    l3_ok = (
        l3_full_tp == expected["l3_micro_tp"]
        and l3_oracle == expected["l3_micro_target"]
        and totals_calc == ov_doc["totals"]
        and totals_calc["full_fp"] == 0
        and l3_f1_ok
        and ui_overlap["totals"] == totals_calc
        and ui_overlap["target_total"] == l3_oracle
        and ui_overlap["full_returned"] == l3_full_ret
        and ui_overlap["retrieval_returned"] == l3_bm_ret
        and ui_overlap["union_correct"] == l3_oracle - totals_calc["missed_by_both"]
        and ov_doc["bm25_256k_prompt_tokens"] == bm25_prompts
        and ui_overlap["bm25_256k_prompt_tokens"] == bm25_prompts
    )
    record(
        "b2_level3",
        l3_ok,
        (
            f"full={l3_full_tp}/{l3_full_ret} prec (fp={totals_calc['full_fp']}), "
            f"bm25={l3_bm_tp}/{l3_bm_ret} prec (fp={totals_calc['retrieval_fp']}), "
            f"recall={l3_full_tp}/{l3_oracle} ({recall_pct:.1f}%), "
            f"overlap={totals_calc['shared']}/{totals_calc['full_only']}/{totals_calc['retrieval_only']}/{totals_calc['missed_by_both']}"
        ),
    )

    all_prs = b1.get("all_prs", [])
    holds = sum(1 for p in all_prs if p.get("full_arm", {}).get("verdict") == "HOLD")
    ships = sum(1 for p in all_prs if p.get("full_arm", {}).get("verdict") == "SHIP")
    b1_conf = sum(
        1 for p in all_prs if p.get("full_arm", {}).get("probe_status") == "CONFIRMED_PROBE"
    )
    featured = b1["featured_slots"]
    by_head = {p["head_sha"]: p for p in all_prs}
    featured_heads = [p["head_sha"] for p in featured]
    verdict_agreement = sum(p["full_arm"]["verdict"] == p["bm25_arm"]["verdict"] for p in all_prs)
    b1_ok = (
        len(by_head) == len(all_prs)
        and len(set(featured_heads)) == len(featured_heads)
        and featured_heads
        == sorted(featured_heads, key=lambda head: hashlib.sha256(head.encode()).hexdigest())
        and [p["slot"] for p in featured] == ["PR-A", "PR-B", "PR-C", "PR-D", "PR-E"]
        and all(by_head.get(p["head_sha"]) == p for p in featured)
        and all(p.get("slot") is None for p in all_prs if p["head_sha"] not in featured_heads)
        and verdict_agreement == len(all_prs)
        and len(all_prs) == expected["b1_pr_count"]
        and holds == expected["b1_holds"]
        and ships == expected["b1_ships"]
        and b1_conf == expected["b1_confirmed_probes"]
        and len(b1.get("featured_slots", [])) == 5
    )
    record(
        "b1_watchlist",
        b1_ok,
        f"prs={len(all_prs)} (featured=5), holds={holds}, ships={ships}, confirmed={b1_conf}, agreement={verdict_agreement}/{len(all_prs)}",
    )

    b3_rows = b3.get("rows", [])
    cs = sum(int(r["cited_supported"]) for r in b3_rows)
    cc = sum(int(r["cited_count"]) for r in b3_rows)
    fp = sum(int(r["control_fp"]) for r in b3_rows)
    tc = sum(int(r["control_count"]) for r in b3_rows)
    nl = (cs / cc) - (fp / tc) if (cc and tc) else 0.0
    row_scores_ok = all(
        r["cited_count"] > 0
        and r["control_count"] > 0
        and 0 <= r["cited_supported"] <= r["cited_count"]
        and 0 <= r["control_fp"] <= r["control_count"]
        and abs(
            r["net_lift"]
            - (r["cited_supported"] / r["cited_count"] - r["control_fp"] / r["control_count"])
        )
        <= 0.0002
        for r in b3_rows
    )
    b3_ok = (
        row_scores_ok
        and b3["total_gates"] == cc + tc
        and cs == expected["b3_cited_supported"]
        and cc == expected["b3_cited_count"]
        and fp == expected["b3_control_fp"]
        and tc == expected["b3_control_count"]
        and abs(nl - expected["b3_net_lift"]) <= 0.0002
    )
    record(
        "b3_relevance",
        b3_ok,
        f"cited={cs}/{cc}, unrelated_fp={fp}/{tc}, net_lift={nl:+.4f}",
    )

    # 4. S6 replay output
    s6_lines = [
        json.loads(line)
        for line in (CAPSULE_DIR / "s6_uds_replay.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    urls = [row.get("url") for row in s6_lines]
    expected_replay = [
        {
            "case": case,
            "status": "HTTP/1.1 200 OK",
            "url": url,
            "scope_server": ["/tmp/remand-uds.sock", None],
        }
        for case, url in (
            ("HTTP/1.0 no Host", "http:///tmp/remand-uds.sock:None/inspect"),
            ("HTTP/1.0 with Host", "http://example.test/inspect"),
        )
    ]
    s6 = b2["s6_end_to_end"]
    s6_ok = (
        s6_lines == expected_replay
        and s6["cases"] == s6_lines
        and s6["script_source"] == (CAPSULE_DIR / "s6_uds_replay.py").read_text(encoding="utf-8")
        and s6["script_path"] == str((CAPSULE_DIR / "s6_uds_replay.py").relative_to(ROOT))
        and s6["dockerfile_path"] == str((CAPSULE_DIR / "Dockerfile.s6").relative_to(ROOT))
    )
    record("s6_uds_replay", s6_ok, f"cases={len(s6_lines)}, urls={urls}")

    # 5. Secret and local-path scan across capsule files + manifest
    scan_paths = sorted({ROOT / rel for rel in files} | {MANIFEST_PATH})
    scan_hits: list[str] = []
    for p in scan_paths:
        text = p.read_text(encoding="utf-8")
        for label, pat in SECRET_PATTERNS:
            m = pat.search(text)
            if m:
                scan_hits.append(f"{p.name}:{label}@{m.start()}")
    record(
        "secret_and_path_scan",
        not scan_hits,
        "; ".join(scan_hits) if scan_hits else f"clean across {len(scan_paths)} file(s)",
    )

    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name:<22} {detail}")
    print(f"{passed} of {len(checks)} passed.")
    print(
        "Scope: verifies committed public capsule hashes, ledger arithmetic, and replay "
        "outputs offline; does not re-call provider APIs or establish third-party timestamping."
    )
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
