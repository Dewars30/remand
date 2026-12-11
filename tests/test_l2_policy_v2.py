import pytest

from remand.bundle.l2_policy_v2 import _ref_pattern, fit_to_budget, leak_check

REPO = "python-pillow/Pillow"
CUTOFF = "2021-06-29T13:19:35Z"


def _item(path: str, ts: str, text: str = "x") -> dict[str, str]:
    return {"source_path": path, "timestamp_or_turn": ts, "text": text}


def test_ref_pattern_matches_fix_pr_references_only() -> None:
    ref = _ref_pattern(REPO, 5564)
    assert ref.search("see #5564")
    assert ref.search("https://github.com/python-pillow/Pillow/pull/5564")
    assert not ref.search("see #55640 and #556")


def test_leak_check_rejects_post_cutoff_and_fix_pr() -> None:
    leak_check([_item("github/issue/1", "2021-06-29T13:19:34Z")], CUTOFF, REPO, 5564)
    with pytest.raises(AssertionError):
        leak_check([_item("github/issue/1", "2021-06-29T13:19:35Z")], CUTOFF, REPO, 5564)
    with pytest.raises(AssertionError):
        leak_check(
            [_item("github/issue/2", "2021-01-01T00:00:00Z", "fixed in #5564")], CUTOFF, REPO, 5564
        )


def test_fit_to_budget_drops_oldest_first() -> None:
    items = [
        _item(f"git/commit/{i}", f"2021-01-0{i + 1}T00:00:00Z", "word " * 100) for i in range(5)
    ]
    kept, dropped = fit_to_budget(items, other_layers_tokens=0, max_tokens=300)
    assert dropped == 5 - len(kept) and dropped > 0
    assert kept == items[dropped:]
