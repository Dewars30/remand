"""E4 needle pass: diff parsing, identifier choice, L1 grep, Snap request and brief. No API."""

from __future__ import annotations

from typing import Any

from remand.eval import needle as nd

DIFF = """diff --git a/src/pkg/core.py b/src/pkg/core.py
index 1..2 100644
--- a/src/pkg/core.py
+++ b/src/pkg/core.py
@@ -10,4 +10,9 @@ class Resolver:
     def lookup(self, key):
-        raise KeyError(key)
+        # Prefer a near match instead of raising
+        return self._nearest_key(key)
+
+    def _nearest_key(self, key):
+        \"\"\"Return the closest key by edit distance.\"\"\"
+        return min(self.table, key=lambda k: edit_distance(k, key))
diff --git a/tests/test_core.py b/tests/test_core.py
--- a/tests/test_core.py
+++ b/tests/test_core.py
@@ -3,2 +3,2 @@ def test_lookup_missing():
-    with raises(KeyError): Resolver().lookup("zz")
+    assert Resolver().lookup("zz") == "za"
"""


def _rec(rid: str, path: str, text: str, layer: str = "L1_REPO") -> dict[str, Any]:
    return {
        "record_id": rid,
        "layer": layer,
        "source_path": path,
        "timestamp_or_turn": "t",
        "text": text,
    }


RECORDS = [
    _rec(
        "L1-0001",
        "src/pkg/core.py",
        "class Resolver:\n    def lookup(self, key):\n        raise KeyError(key)",
    ),
    _rec(
        "L1-0002",
        "tests/test_core.py",
        "def test_lookup_missing():\n    with raises(KeyError): Resolver().lookup('zz')",
    ),
    _rec("L1-0003", "src/pkg/cli.py", "from pkg.core import Resolver\nResolver().lookup(arg)"),
    _rec(
        "L1-0004",
        "tests/test_cli.py",
        "def test_cli_missing_key():\n    with raises(KeyError):\n        Resolver().lookup('nope')",
    ),
    _rec("L2-0001", "github/issue/1", "Resolver lookup must raise KeyError", layer="L2_GOVERNANCE"),
    *[_rec(f"L1-{i:04d}", f"src/pkg/m{i}.py", "import os\nx = 1") for i in range(5, 40)],
]


def test_parse_unified_diff() -> None:
    files = nd.parse_unified_diff(DIFF)
    assert [f.path for f in files] == ["src/pkg/core.py", "tests/test_core.py"]
    assert files[0].hunk_context == ["class Resolver:"]
    assert files[0].removed == ["        raise KeyError(key)"]


def test_identifiers_skip_prose_and_prefer_specific_names() -> None:
    idents = nd.changed_identifiers(nd.parse_unified_diff(DIFF), RECORDS)
    assert idents[:2] == ["_nearest_key", "Resolver"]
    for prose in ("Prefer", "near", "closest", "edit"):
        assert prose not in idents
    assert "lookup" in idents and "KeyError" not in idents  # builtin name is a stopword


def test_grep_ranks_untouched_tests_then_callers_then_changed_files() -> None:
    needle = nd.build_needle_pass(RECORDS, DIFF)
    paths = [h.path for h in needle.hits["lookup"]]
    assert paths == ["tests/test_cli.py", "src/pkg/cli.py", "src/pkg/core.py", "tests/test_core.py"]
    assert all(h.record_id.startswith("L1-") for hs in needle.hits.values() for h in hs)
    assert "tests/test_cli.py" in needle.test_files


def test_snap_request_is_one_choice_over_symbols_and_tests() -> None:
    needle = nd.build_needle_pass(RECORDS, DIFF)
    state, questions = nd.build_snap_needle_request(needle, DIFF) or ("", {})
    ((name, q),) = questions.items()
    assert name == nd.SNAP_FOCUS_QUESTION and q["type"] == "choice"
    assert "symbol:lookup" in q["criteria"] and "test:tests/test_cli.py" in q["criteria"]
    assert "tests/test_cli.py" in state


def test_brief_follows_snap_ranking_and_is_deterministic() -> None:
    needle = nd.build_needle_pass(RECORDS, DIFF)
    ranking = [("symbol:lookup", 0.7), ("symbol:Resolver", 0.3)]
    brief = nd.needle_brief(needle, ranking)
    assert brief.index("## lookup") < brief.index("## Resolver")
    assert brief == nd.needle_brief(nd.build_needle_pass(RECORDS, DIFF), ranking)


def test_no_diff_means_no_snap_call() -> None:
    needle = nd.build_needle_pass(RECORDS, "no patch here")
    assert needle.identifiers == [] and nd.build_snap_needle_request(needle, "") is None
    assert "no L1_REPO lines" in nd.needle_brief(needle, None)
