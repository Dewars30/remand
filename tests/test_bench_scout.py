from remand.bench.scout import _nl, apply_cmd, is_test_path, split_patch

PATCH = (
    "diff --git a/src/pkg/mod.py b/src/pkg/mod.py\n--- a/src/pkg/mod.py\n+++ b/src/pkg/mod.py\n@@ -1 +1 @@\n-a\n+b\n"
    "diff --git a/tests/test_mod.py b/tests/test_mod.py\nnew file mode 100644\n"
)


def test_split_patch_paths():
    assert [p for p, _ in split_patch(PATCH)] == ["src/pkg/mod.py", "tests/test_mod.py"]


def test_is_test_path():
    assert is_test_path("tests/test_cli.py")
    assert is_test_path("test_edge_cases.py")
    assert is_test_path("pkg/conftest.py")
    assert not is_test_path("src/pkg/mod.py")


def test_nl_adds_trailing_newline_once():
    assert _nl("x") == "x\n"
    assert _nl("x\n") == "x\n"


def test_apply_cmd_is_per_block_and_reports_failures():
    cmd = apply_cmd("gold")
    assert "/patches/gold.d/*.diff" in cmd and "APPLY_FAIL" in cmd
