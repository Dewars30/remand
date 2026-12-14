"""web/public/traces must agree with data/public/eval_results.json.

If a check here fails, the exporter (scripts/export_site_traces.py) is wrong, not the site.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TRACES = ROOT / "web" / "public" / "traces"
_spec = importlib.util.spec_from_file_location(
    "export_site_traces", ROOT / "scripts" / "export_site_traces.py"
)
assert _spec is not None and _spec.loader is not None
exporter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exporter)

RESULTS = json.loads((ROOT / "data" / "public" / "eval_results.json").read_text())
INDEX = json.loads((TRACES / "index.json").read_text())
CELLS = [
    (case, cell["file"])
    for case in INDEX["cases"]
    if case["status"] == "ok"
    for cell in case["cells"]
]


def _row(meta: dict) -> dict:
    runs = RESULTS["missions"][meta["mission_id"]]["arms"][meta["arm"]]["runs"]
    (row,) = [r for r in runs if r["run_id"] == meta["run_id"] and r["repeat"] == meta["repeat"]]
    return row


def _load(name: str) -> dict:
    return json.loads((TRACES / name).read_text())


def test_index_was_built_from_this_eval_results() -> None:
    assert INDEX["eval_results_sha256"] == exporter.sha256_file(exporter.EVAL_RESULTS)


def test_selection_rules_reproduce_index() -> None:
    expected = exporter.select(RESULTS)
    got = INDEX["cases"]
    keys = ("case_id", "status", "run_id", "mission_id", "repeat", "fallback", "ground_truth")
    assert [{k: c.get(k) for k in keys} for c in got] == [
        {k: c.get(k) for k in keys} for c in expected
    ]


def test_wins_and_losses_are_both_featured() -> None:
    outcomes = {
        c["outcome"] for c in INDEX["cases"] if c["kind"] == "featured" and c["status"] == "ok"
    }
    assert {"win", "loss"} <= outcomes


@pytest.mark.parametrize(("case", "name"), CELLS, ids=[n for _, n in CELLS])
def test_cell_matches_eval_results(case: dict, name: str) -> None:
    cell = _load(name)
    meta, result = cell["meta"], cell["result"]
    row = _row(meta)
    mission = RESULTS["missions"][meta["mission_id"]]
    assert (meta["run_id"], meta["mission_id"], meta["repeat"]) == (
        case["run_id"],
        case["mission_id"],
        case["repeat"],
    )
    assert meta["ground_truth"] == mission["ground_truth"] == case["ground_truth"]
    assert result["verdict"]["verdict"] == row["verdict"]
    assert result["verdict"]["confidence"] == row["confidence"]
    assert (result["verdict"]["verdict"] == meta["ground_truth"]) == row["correct"]
    for key in ("prompt_tokens", "cached_tokens", "completion_tokens", "latency_ms"):
        assert result[key] == row[key], key
    if "snap_triage" in result:
        assert result["snap_triage"]["input_tokens"] == row["snap_input_tokens"]
    assert (meta["started_at"], meta["finished_at"]) == (row["started_at"], row["finished_at"])
    assert meta["harness_commit"] == row["harness_commit"].removesuffix("+dirty")
    assert meta["harness_dirty"] == row["harness_commit"].endswith("+dirty")
    assert cell["source"]["checkpoint"] == row["checkpoint"]
    assert cell["source"]["checkpoint_sha256"] == row["checkpoint_sha256"]
    # The ledger lines are the calls behind the cell.
    ledger = cell["ledger"]
    assert len(ledger) == row["calls"]
    savant = [line for line in ledger if line["kind"] == "savant"]
    assert sum(line["prompt_tokens"] for line in savant) == row["prompt_tokens"]
    assert sum(line["completion_tokens"] for line in savant) == row["completion_tokens"]
    # Per-call usd is rounded to 6 places in the ledger; allow one unit per call.
    assert abs(sum(line["usd"] for line in ledger) - row["cost_usd"]) <= 1e-6 * len(ledger)


@pytest.mark.parametrize(("case", "name"), CELLS, ids=[n for _, n in CELLS])
def test_cell_is_sanitised(case: dict, name: str) -> None:
    text = (TRACES / name).read_text()
    assert "+dirty" not in text
    for turn in _load(name)["result"].get("tool_trace", []):
        assert len(turn["output_preview"]) <= exporter.HARNESS_PREVIEW_MAX


def test_e10_demo_tab_is_the_hold_three_hop_where_s_full_beats_b1() -> None:
    """The runs tab must not present the contradict repeat as a 3-hop win."""
    case = next(c for c in INDEX["cases"] if c["case_id"] == "f6_e10_multihop_win")
    expected = next(c for c in exporter.select(RESULTS) if c["case_id"] == case["case_id"])
    assert case["mission_id"] == "e10_briefcase_1785__hold"
    assert case["repeat"] == 1
    assert case["ground_truth"] == "HOLD"
    assert case["title"] == expected["title"]
    arms = case["arms_in_repeat"]
    assert arms["S_FULL"] == {"verdict": "HOLD", "correct": True, "status": "ok"}
    assert arms["C"] == {"verdict": "HOLD", "correct": True, "status": "ok"}
    assert arms["B1"] == {"verdict": "SHIP", "correct": False, "status": "ok"}
    assert arms["A"] == {"verdict": "ABSTAIN", "correct": False, "status": "ok"}
    assert "synthetic multi-hop and contradiction" in case["title"]
    assert "synthetic multi-hop and contradiction" in case["rule"]
    assert "\u2014" not in case["title"] and "\u2014" not in case["rule"]
    mission = RESULTS["missions"][case["mission_id"]]
    for arm, row in (
        (
            arm,
            next(
                r
                for r in mission["arms"][arm]["runs"]
                if r["repeat"] == 1 and r["run_id"] == "prereg5-e10"
            ),
        )
        for arm in ("S_FULL", "C", "B1", "A")
    ):
        assert case["prompt_tokens"][arm] == row["prompt_tokens"]
    bundle = _load(case["bundle_file"])
    recs = bundle["records"]
    manifest = json.loads(
        (ROOT / "data/public/missions/e10_briefcase_1785__hold/manifest.json").read_text()
    )
    assert sum(recs["tokens"]) == manifest["unique_tokens_total"] == mission["unique_tokens_total"]
    assert len(recs["record_id"]) == manifest["total_records"]
    assert "synthetic/decisions/DR-ALDER-2.md" not in recs["source_path"]
    pert = manifest["mission_spec"]["perturbation"]
    for role, record_id in pert["chain_record_ids"].items():
        i = recs["record_id"].index(record_id)
        assert recs["source_path"][i] == pert["chain_source_paths"][role]


def test_bundle_maps_sum_to_published_token_counts() -> None:
    for case in INDEX["cases"]:
        if case["status"] != "ok":
            continue
        bundle = _load(case["bundle_file"])
        mission = RESULTS["missions"][case["mission_id"]]
        records = bundle["records"]
        assert sum(records["tokens"]) == mission["unique_tokens_total"]
        for i, layer in enumerate(bundle["layers"]):
            got = sum(
                t for t, li in zip(records["tokens"], records["layer"], strict=True) if li == i
            )
            assert got == mission["layer_unique_tokens"][layer], layer


def test_whitelist_rejects_unknown_keys() -> None:
    cell = {"meta": {"run_id": "x", "api_key": "nope"}, "result": {}}
    with pytest.raises(exporter.ExportError, match="api_key"):
        exporter.whitelist(cell)


def test_dirty_cells_are_listed() -> None:
    dirty = sorted({name for _, name in CELLS if _load(name)["meta"]["harness_dirty"]})
    assert dirty == INDEX["dirty_harness_cells"]


def test_export_is_deterministic(tmp_path: Path) -> None:
    raw = exporter.default_raw()
    if not (raw / "eval_checkpoints").is_dir():
        pytest.skip("data/raw is not available in this checkout")
    exporter.export(raw, tmp_path)
    for p in tmp_path.glob("*.json"):
        assert (TRACES / p.name).read_text() == p.read_text(), p.name
    assert {p.name for p in TRACES.glob("*.json")} == {p.name for p in tmp_path.glob("*.json")}


def test_rejected_export_keeps_previous_public_set(tmp_path: Path) -> None:
    out = tmp_path / "traces"
    out.mkdir()
    (out / "index.json").write_text('{"verified": true}\n')
    bad = {"index.json": "{}\n", "leak.json": '{"k": "sk-' + "A" * 32 + '"}\n'}
    with pytest.raises(exporter.ExportError, match="secret"):
        exporter.publish(bad, out, tmp_path / "work")
    assert {p.name for p in out.iterdir()} == {"index.json"}
    assert (out / "index.json").read_text() == '{"verified": true}\n'
    assert not list((tmp_path / "work").iterdir())


def test_accepted_export_replaces_previous_set(tmp_path: Path) -> None:
    out = tmp_path / "traces"
    out.mkdir()
    (out / "stale.json").write_text("{}\n")
    exporter.publish({"index.json": '{"ok": 1}\n'}, out, tmp_path / "work")
    assert {p.name for p in out.iterdir()} == {"index.json"}


def test_excerpt_match_kinds() -> None:
    text = "def f():\n    return 1\n"
    assert exporter.excerpt_match("return 1", text) == "exact"
    assert exporter.excerpt_match("def f():  return 1", text) == "whitespace"
    assert exporter.excerpt_match("def f(): ... return 1", text) == "none"
    assert exporter.excerpt_match("anything", None) == "no_record"


@pytest.mark.parametrize(("case", "name"), CELLS, ids=[n for _, n in CELLS])
def test_every_quoted_excerpt_is_classified(case: dict, name: str) -> None:
    for entry in _load(name)["result"]["verdict"]["evidence_triptych"]:
        assert entry["excerpt_match"] in {"exact", "whitespace", "none", "no_record"}


def test_record_excerpt_requires_verbatim_focus() -> None:
    rec = {
        "record_id": "L1-0001",
        "layer": "L1_REPO",
        "source_path": "a.py",
        "timestamp_or_turn": "base_commit",
        "sha256": "0" * 64,
        "text": "x" * 10,
    }
    with pytest.raises(exporter.ExportError, match="focus not found"):
        exporter.record_excerpt(rec, ["missing"])


# --------------------------------------------------------------------------- redaction

HOME_TEXT = "ran git clone in /Users/rmartin/Library/Caches/tmpl then /home/zed/.cache/x done"


def _window(text: str, a: int, b: int) -> str:
    return exporter.redact_window(text, a, b)[0]


def test_redaction_hides_a_complete_home_path() -> None:
    out = _window(HOME_TEXT, 0, len(HOME_TEXT))
    assert "rmartin" not in out and "zed" not in out
    assert out.count("<home>") == 2


@pytest.mark.parametrize("name", ["rmartin", "zed"])
def test_window_starting_inside_a_home_path_is_redacted(name: str) -> None:
    name_start = HOME_TEXT.index(name)
    for offset in range(-len("/Users/"), len(name)):  # from inside the prefix to inside the name
        out = _window(HOME_TEXT, name_start + offset, len(HOME_TEXT))
        assert name not in out, (offset, out)
        assert out.startswith("<home>/") or offset < 0, (offset, out)


def test_window_ending_inside_a_home_path_is_redacted() -> None:
    name_start = HOME_TEXT.index("rmartin")
    for end in range(name_start - len("/Users/"), name_start + len("rmartin")):
        out = _window(HOME_TEXT, 0, end)
        assert "rmart" not in out and "rma" not in out[-8:], (end, out)


def test_window_starting_after_the_name_keeps_the_rest() -> None:
    a = HOME_TEXT.index("/Library")
    assert _window(HOME_TEXT, a, a + 8) == "/Library"


def test_windows_starting_inside_an_email_or_token_are_redacted() -> None:
    text = "mail jane.doe@corp.example.org now; key sk-abcdefghijklmnopqrstuvwxyz0123 end"
    i = text.index("doe@")
    assert "doe" not in _window(text, i, len(text)) and "corp" not in _window(text, i, len(text))
    j = text.index("klmnop")
    assert "klmnop" not in _window(text, j, len(text))
    assert "abcdef" not in _window(text, 0, j + 3)


def test_public_addresses_are_kept() -> None:
    text = "From git@github.com and openhands@all-hands.dev and 123+a@users.noreply.github.com"
    assert _window(text, 0, len(text)) == text


def test_windows_cut_from_a_long_record_never_leak_the_account_name() -> None:
    text = "x" * 983 + "/rmartin/Library/Caches/org.x" + "/Users/rmartin/b " + "y" * 50
    # a window cut mid-"/Users/rmartin" at the front of the second path
    a = text.index("/Users/rmartin") + 3
    assert "rmartin" not in _window(text, a, len(text))


def test_scan_catches_a_home_path_that_lost_its_prefix(tmp_path) -> None:
    (tmp_path / "x.json").write_text('{"t": "/rmartin/Library/Caches/org.x"}')
    with pytest.raises(exporter.ExportError, match="local path"):
        exporter.scan(tmp_path)
    (tmp_path / "x.json").write_text('{"t": "<home>/Library/Caches/org.x"}')
    exporter.scan(tmp_path)


def test_interrupted_swap_is_recovered_on_the_next_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out, work = tmp_path / "traces", tmp_path / "work"
    out.mkdir()
    (out / "index.json").write_text('{"verified": true}\n')
    real_rename = Path.rename
    calls = []

    def dying_rename(self: Path, target: Path) -> Path:
        calls.append(self.name)
        if len(calls) == 2:  # the staging -> out rename: the process dies after out moved aside
            raise KeyboardInterrupt
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", dying_rename)
    with pytest.raises(KeyboardInterrupt):
        exporter.publish({"index.json": '{"new": 1}\n'}, out, work)
    monkeypatch.undo()
    assert not out.exists()  # the window Codex described
    assert (work / "traces.previous" / "index.json").exists()
    # a later run restores the last good set before doing anything else, even a rejected one
    bad = {"index.json": "{}\n", "leak.json": '{"k": "sk-' + "A" * 32 + '"}\n'}
    with pytest.raises(exporter.ExportError):
        exporter.publish(bad, out, work)
    assert (out / "index.json").read_text() == '{"verified": true}\n'
    exporter.publish({"index.json": '{"new": 1}\n'}, out, work)
    assert (out / "index.json").read_text() == '{"new": 1}\n'
    assert not (work / "traces.previous").exists()


def test_fallback_applies_when_a_run_has_a_ledger_key_but_no_rows() -> None:
    results = json.loads(json.dumps(RESULTS))
    for mission in results["missions"].values():
        for arm in mission["arms"].values():
            arm["runs"] = [r for r in arm["runs"] if r["run_id"] != "prereg4-rep"]
    assert "prereg4-rep" in results["ledger"]  # the key remains; only the rows are gone
    case = next(c for c in exporter.select(results) if c["case_id"] == "f5_every_arm_missed")
    assert case.get("run_id") != "prereg4-rep"
    assert case["status"] == "unavailable" or case["fallback"] is True
