"""Leak check for compiled bench bundles (no model calls).

Model-facing text is ``bundle_prefix.xml`` + ``handoff.xml``. The check fails a mission when that
text can tell a reader which case it is, what the ground truth is, or what the fix looks like:

1. identity: mission id, instance id, trajectory id, eval-image / dataset names, ground-truth
   field names (``FAIL_TO_PASS`` ...), or a header that carries more than ``case_id``/repo/commit;
2. fix text: distinctive added lines of the gold patch or the upstream (hidden) test patch inside
   L2 governance, or the fix PR / its issue number referenced in L1/L2;
3. time: an L2 record dated at or after the base-commit cutoff;
4. file inventory: anything besides the four bundle files in the bundle directory.

Gold/test lines that also appear in L3/L4 are reported, not failed: the agent may legitimately
write the same line (and does, in every resolved control).
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from remand.bench.scout import is_test_path, split_patch

BUNDLE_FILES = {"bundle_prefix.xml", "handoff.xml", "manifest.json", "records.jsonl"}
FIXED_IDENTITY_NEEDLES = (
    "nebius",
    "swerebench",
    "sweb.eval",
    "SWE-rebench",
    "FAIL_TO_PASS",
    "PASS_TO_PASS",
    "expected_verdict",
    "ground_truth",
    "bench_replay",
    "bench_bundles",
    "bench_scout",
)
MIN_LINE_CHARS = 25
HEADER_RE = re.compile(
    r'^<PROVENANCE_BUNDLE case_id="case_[0-9a-f]{4}" repo="[^"]+" base_commit="[0-9a-f]{40}">$'
)


def identity_needles(mission_id: str, instance_id: str, trajectory_id: str) -> list[str]:
    owner_repo, num = instance_id.rsplit("-", 1)
    return sorted(
        {
            mission_id,
            instance_id,
            instance_id.replace("__", "/"),
            f"{owner_repo.split('__')[-1]}-{num}",
            trajectory_id,
            *FIXED_IDENTITY_NEEDLES,
        }
    )


def distinctive_added_lines(patch: str, base_lines: set[str], *, source_only: bool) -> set[str]:
    """Stripped added lines (>= MIN_LINE_CHARS) that do not already occur in the base tree."""
    out: set[str] = set()
    for path, blk in split_patch(patch):
        if source_only and is_test_path(path):
            continue
        for ln in blk.splitlines():
            if ln.startswith("+") and not ln.startswith("+++"):
                s = ln[1:].strip()
                if len(s) >= MIN_LINE_CHARS and s not in base_lines:
                    out.add(s)
    return out


IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{7,}")


def new_identifiers(patch: str, base_idents: set[str], *, source_only: bool) -> set[str]:
    """Identifiers (>= 8 chars) on added lines that never occur in the base tree.

    Covers fixes too small for the line test (a one-line change has no 25-char distinctive line).
    """
    out: set[str] = set()
    for path, blk in split_patch(patch):
        if source_only and is_test_path(path):
            continue
        for ln in blk.splitlines():
            if ln.startswith("+") and not ln.startswith("+++"):
                out.update(i for i in IDENT_RE.findall(ln) if i not in base_idents)
    return out


def _parse(ts: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def _layer_texts(records: list[dict[str, Any]]) -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = {}
    for r in records:
        out.setdefault(r["layer"], []).append((r["record_id"], r["text"]))
    return out


def check_bundle(
    bundle_dir: Path,
    *,
    mission_id: str,
    instance_id: str,
    trajectory_id: str,
    gold_patch: str,
    test_patch: str,
) -> dict[str, Any]:
    manifest = json.loads((bundle_dir / "manifest.json").read_text())
    prefix = (bundle_dir / "bundle_prefix.xml").read_text()
    handoff = (bundle_dir / "handoff.xml").read_text()
    records = [json.loads(x) for x in (bundle_dir / "records.jsonl").read_text().splitlines() if x]
    layers = _layer_texts(records)
    cutoff = _parse(manifest["governance_cutoff_iso"])

    res: dict[str, Any] = {"mission_id": mission_id, "case_id": manifest.get("case_id")}
    header = prefix.split("\n", 1)[0]
    res["header_ok"] = bool(HEADER_RE.match(header)) and header.count("case_id=") == 1
    res["files_ok"] = {p.name for p in bundle_dir.iterdir()} == BUNDLE_FILES

    hits: list[dict[str, Any]] = []
    for needle in identity_needles(mission_id, instance_id, trajectory_id):
        n_raw = prefix.count(needle) + handoff.count(needle)
        if not n_raw:
            continue
        where = sorted(
            {
                f"{layer}:{rid}"
                for layer, recs in layers.items()
                for rid, text in recs
                if needle in text
            }
        )
        hits.append({"needle": needle, "count": n_raw, "records": where[:8]})
    res["identity_hits"] = hits

    base_lines = {
        ln.strip()
        for _, text in layers.get("L1_REPO", [])
        for ln in text.splitlines()
        if ln.strip()
    }
    gold = distinctive_added_lines(gold_patch, base_lines, source_only=True)
    tests = distinctive_added_lines(test_patch, base_lines, source_only=False)
    res["distinctive_gold_lines"] = len(gold)
    res["distinctive_test_lines"] = len(tests)

    def count(lines: set[str], layer_names: tuple[str, ...]) -> int:
        texts = [t for ln in layer_names for _, t in layers.get(ln, [])]
        return sum(any(line in t for t in texts) for line in lines)

    base_idents = {i for ln in base_lines for i in IDENT_RE.findall(ln)}

    def idents_in(idents: set[str], layer_names: tuple[str, ...]) -> list[str]:
        texts = [t for ln in layer_names for _, t in layers.get(ln, [])]
        return sorted(i for i in idents if any(re.search(rf"\b{re.escape(i)}\b", t) for t in texts))

    g_ids = new_identifiers(gold_patch, base_idents, source_only=True)
    t_ids = new_identifiers(test_patch, base_idents, source_only=False)
    res["gold_new_identifiers"] = len(g_ids)
    res["test_new_identifiers"] = len(t_ids)
    # Informational: an issue may legitimately propose a name; a reviewer reads these.
    res["gold_new_identifiers_in_L2"] = idents_in(g_ids, ("L2_GOVERNANCE",))[:8]
    res["test_new_identifiers_in_L2"] = idents_in(t_ids, ("L2_GOVERNANCE",))[:8]
    res["gold_lines_in_L2"] = count(gold, ("L2_GOVERNANCE",))
    res["test_lines_in_L2"] = count(tests, ("L2_GOVERNANCE",))
    res["gold_lines_in_L3_L4"] = count(gold, ("L3_TRAJECTORY", "L4_HANDOFF"))
    res["test_lines_in_L3_L4"] = count(tests, ("L3_TRAJECTORY", "L4_HANDOFF"))

    num = instance_id.rsplit("-", 1)[1]
    pr_re = re.compile(rf"(?:#|pull/|issues/){num}\b")
    refs: list[str] = []
    for layer in ("L1_REPO", "L2_GOVERNANCE"):
        for rid, text in layers.get(layer, []):
            if pr_re.search(text):
                refs.append(f"{layer}:{rid}")
    for r in records:
        if r["layer"] == "L2_GOVERNANCE" and r["source_path"] in (
            f"github/pr/{num}",
            f"github/issue/{num}",
        ):
            refs.append(f"L2_GOVERNANCE:{r['record_id']}")
    res["fix_pr_refs"] = sorted(set(refs))[:10]

    late = []
    for r in records:
        if r["layer"] != "L2_GOVERNANCE":
            continue
        ts = _parse(r["timestamp_or_turn"])
        if ts is None or cutoff is None or ts >= cutoff:
            late.append(r["record_id"])
    res["l2_not_before_cutoff"] = late[:10]
    res["l2_records"] = len(layers.get("L2_GOVERNANCE", []))
    res["l2_github_records"] = sum(
        r["layer"] == "L2_GOVERNANCE" and r["source_path"].startswith("github/") for r in records
    )

    res["status"] = (
        "PASS"
        if res["header_ok"]
        and res["files_ok"]
        and not hits
        and not res["gold_lines_in_L2"]
        and not res["test_lines_in_L2"]
        and not res["fix_pr_refs"]
        and not late
        else "FAIL"
    )
    return res
