"""The public number blocks must match what scripts/render_claims.py renders from data/public."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "render_claims", ROOT / "scripts" / "render_claims.py"
)
assert _spec is not None and _spec.loader is not None
render_claims = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(render_claims)


def test_committed_claims_match_data() -> None:
    rendered = render_claims.render_all(render_claims.load_data())
    stale = [str(p.relative_to(ROOT)) for p, text in rendered.items() if p.read_text() != text]
    assert not stale, f"run `make claims`: {stale}"


def test_turn_convention_is_zero_indexed() -> None:
    assert render_claims.turn_ref("L3-0159") == "turn 158 (L3-0159)"


def test_scores_count_only_published_missions() -> None:
    data = render_claims.load_data()
    scored = render_claims.scored_missions(data)
    scores = render_claims.arm_scores(data)
    assert all(data["missions"][m]["result"] for m in scored)
    assert scores["C"]["total"] == len(scored)


def test_entry_blurb_fits_form_limit() -> None:
    assert len(render_claims.entry_blurb(render_claims.load_data())) <= 500
