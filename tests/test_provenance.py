"""Provenance of the pre-registered runs whose harness_commit ends in `+dirty`.

The harness appends `+dirty` when any tracked file differs from the commit it runs at. The
recorded values are kept as they are; these tests check the two facts the note in
docs/EXPERIMENT_LEDGER.md ("Provenance notes") rests on.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EVAL_RESULTS = ROOT / "data" / "public" / "eval_results.json"
DIRTY_COMMIT = "70acb95dc6fd6eda7f60ea918d2eae0100915fa9"
NEXT_COMMIT = "2cc12c3"
CODE_PATHS = ("src", "prompts", "experiments", "Makefile", "pyproject.toml")


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)


def _rows(run_ids: set[str]) -> list[tuple[str, dict]]:
    results = json.loads(EVAL_RESULTS.read_text(encoding="utf-8"))
    return [
        (arm, r)
        for m in results["missions"].values()
        for arm, a in m["arms"].items()
        for r in a["runs"]
        if r["run_id"] in run_ids
    ]


def test_e4b_e8_harness_commit_is_recorded_as_dirty() -> None:
    commits = {r["harness_commit"] for _, r in _rows({"prereg2-E4b", "prereg2-E8"})}
    assert commits == {f"{DIRTY_COMMIT}+dirty"}


def test_no_code_prompt_or_prereg_change_before_the_next_commit() -> None:
    if _git("cat-file", "-e", f"{DIRTY_COMMIT}^{{commit}}").returncode != 0 or (
        _git("cat-file", "-e", f"{NEXT_COMMIT}^{{commit}}").returncode != 0
    ):
        pytest.skip("shallow clone: the commits are not available")
    changed = _git("diff", "--name-only", DIRTY_COMMIT, NEXT_COMMIT, "--", *CODE_PATHS)
    assert changed.returncode == 0, changed.stderr
    assert changed.stdout.split() == ["experiments/results/ERROR_TABLES.md"]


def test_every_pre_registered_cell_carries_the_registered_prompt_hash() -> None:
    results = json.loads(EVAL_RESULTS.read_text(encoding="utf-8"))
    registered = results["prompts"]["effective_sha256"]
    rows = _rows({"prereg2-E4b", "prereg2-E8"})
    assert len(rows) == 87  # 6 C_NEEDLE + 27 C + 27 SNAP_L234 + 27 derived ENSEMBLE_HOLD
    for arm, r in rows:
        assert r["prompt_bundle_sha256"] == registered[arm], (arm, r["checkpoint"])


def test_raw_checkpoints_match_registered_prompts_when_present() -> None:
    spec = importlib.util.spec_from_file_location(
        "verify_prompt_hashes", ROOT / "scripts" / "verify_prompt_hashes.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not mod.CHECKPOINTS.is_dir():
        pytest.skip("data/raw is gitignored and not present")
    assert mod.check(["prereg2-E4b", "prereg2-E8"]) == 0


def test_interpreter_is_pinned_to_the_one_the_prompt_hashes_were_computed_on() -> None:
    """The needle prompt hashes include Python's keyword and builtin names, which differ by version.

    The committed hashes match CPython 3.13 and 3.14 and not 3.12 or 3.15, so the project pins 3.13.
    """
    pin = (ROOT / ".python-version").read_text().strip()
    requires = next(
        line
        for line in (ROOT / "pyproject.toml").read_text().splitlines()
        if "requires-python" in line
    )
    assert pin == "3.13"
    assert ">=3.13,<3.14" in requires


def test_prompt_hash_verifier_scopes_ledgers_and_rejects_missing_hashes(
    tmp_path, monkeypatch
) -> None:
    spec = importlib.util.spec_from_file_location(
        "verify_prompt_hashes", ROOT / "scripts" / "verify_prompt_hashes.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    checkpoint_root = tmp_path / "checkpoints"
    early = checkpoint_root / "prereg1-example"
    later = checkpoint_root / "prereg2-example"
    outside = checkpoint_root / "prereg6-example"
    for directory in (early, later, outside):
        directory.mkdir(parents=True)
    results = tmp_path / "results.json"
    results.write_text(
        json.dumps(
            {"prompts": {"effective_sha256": {"ARM": "effective"}, "bundle_sha256": "bundle"}}
        )
    )
    monkeypatch.setattr(mod, "CHECKPOINTS", checkpoint_root)
    monkeypatch.setattr(mod, "EVAL_RESULTS", results)
    (early / "cell.json").write_text(
        json.dumps({"meta": {"arm": "ARM", "prompt_bundle_sha256": "bundle"}})
    )
    later_cell = later / "cell.json"
    meta = {"arm": "ARM", "prompt_bundle_sha256": "bundle", "prompt_effective_sha256": "effective"}
    later_cell.write_text(json.dumps({"meta": meta}))
    (later / "spend_ledger.json").write_text("{}\n{}\n")
    (outside / "cell.json").write_text("not a registered checkpoint")
    assert mod.check(None) == 0
    assert mod.check(["prereg6-example"]) == 2
    assert mod.check(["prereg3-missing"]) == 2
    (early / "cell.json").write_text(
        json.dumps({"meta": {"arm": "UNKNOWN", "prompt_bundle_sha256": "bundle"}})
    )
    assert mod.check(["prereg1-example"]) == 1
    (early / "cell.json").write_text(
        json.dumps({"meta": {"arm": "ARM", "prompt_bundle_sha256": "bundle"}})
    )
    meta.pop("prompt_effective_sha256")
    later_cell.write_text(json.dumps({"meta": meta}))
    assert mod.check(None) == 1
    later_cell.unlink()
    assert mod.check(None) == 1
