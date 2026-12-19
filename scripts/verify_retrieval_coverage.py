"""Replay the published post hoc coverage receipt offline (no model calls)."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "data/public/analysis/prereg/prereg7-dec18"
BUDGETS = [32_000, 96_000, 256_000, 512_000, 1_000_000, 2_000_000, 4_000_000]


def replay(costs: list[int], budget: int) -> tuple[set[int], int]:
    selected = set()
    used = 0
    for rank, cost in enumerate(costs, 1):
        if used + cost > budget:
            if used * 100 > budget * 96:
                break
            continue
        selected.add(rank)
        used += cost
    return selected, used


def verify() -> None:
    data = json.loads((PUBLIC / "retrieval_coverage.json").read_text())
    ledger_path = PUBLIC / "ledger_public.jsonl"
    ledger = {row["cell_id"]: row for row in map(json.loads, ledger_path.read_text().splitlines())}
    capsule = json.loads((PUBLIC / "capsule_manifest.json").read_text())
    checks = json.loads((PUBLIC / "checks_data.json").read_text())["b2"]
    meta = data["metadata"]
    assert meta["schema_version"] == "1.0"
    assert meta["total_chunks"] == 6966
    assert meta["budget_tokenizer"] == "o200k_base"
    assert meta["ledger_sha256"] == hashlib.sha256(ledger_path.read_bytes()).hexdigest()
    assert meta["prefix_sha256"] == capsule["provenance"]["prefix_sha256"]
    ids = {"b2_cold_seam", "b2_bm25_seam"} | {
        f"b2_{arm}l3_{i}" for i in range(1, 4) for arm in ("", "bm25_")
    }
    assert set(meta["requests"]) == ids
    for ident, request in meta["requests"].items():
        assert ledger[ident]["status"] == "ok"
        assert request == {key: ledger[ident][key] for key in ("request_sha256", "prompt_tokens")}

    cases = data["cases"]
    labels = data["receipt"]["target_chunks"]
    assert len(cases) == len(labels) == 13
    expected = [
        (prefix, finding)
        for prefix, arm in (("F", "seam_findings"), ("B", "bm25_seam_findings"))
        for finding in checks[arm]
    ]
    for case, pair, (prefix, finding) in zip(cases, labels, expected, strict=True):
        assert case["id"] == prefix + finding["id"][1:]
        assert case["source"] == finding["id"]
        assert case["reproduced"] is (finding["probe_status"] == "CONFIRMED_PROBE")
        assert len(case["targets"]) == len(pair) == 2
        for target, chunks, side in zip(case["targets"], pair, "ab", strict=True):
            assert target["path"] == finding[f"file_{side}"]
            lines = target["lines"]
            assert lines and lines[0] > 0 and lines == list(range(lines[0], lines[-1] + 1))
            assert chunks and len(set(chunks)) == len(chunks)
            for label in chunks:
                path, chunk_number = label.rsplit("#c", 1)
                assert path == target["path"] and chunk_number.isdecimal()

    queries = data["queries"]
    receipts = data["receipt"]["queries"]
    assert [q["title"] for q in queries] == [
        "Original audit",
        "Original + two words",
        "Two words alone",
        "Known symptom",
        "Known implementation",
    ]
    assert queries[1]["query"] == queries[0]["query"] + " unix socket"
    assert queries[2]["query"] == "unix socket"
    assert queries[3]["query"] == "HTTP/1.0 missing Host header URL port Unix socket"
    for query, receipt in zip(queries, receipts, strict=True):
        costs = receipt["ranked_costs"]
        ranks = receipt["target_ranks"]
        assert 0 < len(costs) <= meta["total_chunks"]
        assert all(type(cost) is int and cost > 0 for cost in costs)
        by_label = {}
        by_rank = {}
        for pair, pair_ranks in zip(labels, ranks, strict=True):
            for chunks, chunk_ranks in zip(pair, pair_ranks, strict=True):
                for label, rank in zip(chunks, chunk_ranks, strict=True):
                    assert type(rank) is int and 0 <= rank <= len(costs)
                    assert by_label.setdefault(label, rank) == rank
                    if rank:
                        assert by_rank.setdefault(rank, label) == label
        assert query["ranks"] == [max(side) for side in ranks[5]]
        selected, _ = replay(costs, 256_000)
        file_ranks = receipt["s6_file_ranks"]
        for file, targets in zip(file_ranks, ranks[5], strict=True):
            assert len(file) == len(set(file))
            assert all(0 < rank <= len(costs) for rank in file)
            assert all(rank in file for rank in targets if rank)
        assert receipt["s6_file_chunks"] == [
            len(selected.intersection(file)) for file in file_ranks
        ]
        assert [cell["limit"] for cell in query["cells"]] == BUDGETS
        for cell in query["cells"]:
            selected, used = replay(costs, cell["limit"])
            assert cell["used"] == used
            assert cell["count"] == len(selected)
            assert cell["values"] == [
                [all(rank in selected for rank in side) for side in pair] for pair in ranks
            ]

    original = queries[0]["cells"][2]
    symptom = queries[3]["cells"][2]
    assert (original["count"], original["used"]) == (419, 255507)
    assert meta["requests"]["b2_bm25_seam"]["prompt_tokens"] == 268115
    assert queries[0]["ranks"] == [1492, 2016]
    assert queries[3]["ranks"] == [49, 251]
    assert receipts[0]["s6_file_chunks"] == [0, 0]
    assert original["values"][5] == [False, False]
    assert symptom["values"][5] == [True, True]

    def complete(cell: dict, prefix: str) -> int:
        return sum(
            case["id"].startswith(prefix) and case["reproduced"] and all(pair)
            for case, pair in zip(cases, cell["values"], strict=True)
        )

    assert [complete(original, p) for p in "FB"] == [0, 6]
    assert [complete(symptom, p) for p in "FB"] == [2, 1]
    print("Verified 35 budget cells, 13 citation pairs and eight recorded ledger links.")
    print(
        "Receipt replay uses published ranks and costs; private quote and request reconstruction is separate."
    )


if __name__ == "__main__":
    verify()
