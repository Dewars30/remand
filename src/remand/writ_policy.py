"""Declarative `.remand.toml` policy configuration and deterministic diff-integrity scanner."""

from __future__ import annotations

import re
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

VerdictChoice = Literal["SHIP", "HOLD", "ABSTAIN"]

DEFAULT_GOVERNANCE_PATHS: list[str] = [
    "CONTRIBUTING.md",
    "SECURITY.md",
    "ARCHITECTURE.md",
    "DESIGN.md",
    "CLAUDE.md",
    "README.md",
    "docs/adr",
    "docs/rfc",
    "adr",
    "rfc",
    "governance",
]

DEFAULT_EXCLUDE_GLOBS: list[str] = [
    "**/*.html",
    "**/*.htm",
    "**/dist/**",
    "**/node_modules/**",
    ".remand-writ/**",
    "data/raw/**",
    "data/private/**",
    "output/**",
]

DEFAULT_PROTECTED_PATHS: list[str] = [
    ".github/workflows/**",
    "tests/**",
    "Tests/**",
    "**/*test*.py",
    "**/*.test.ts",
    "**/*.test.tsx",
    "**/*.spec.ts",
]

_ASSERTION_RE = re.compile(
    r"\b(assert|assertEqual|assertNotEqual|assertRaises|assertIn|assertTrue|assertFalse|pytest\.raises)\b|expect\s*\("
)
_SKIP_MARKER_RE = re.compile(
    r"pytest\.mark\.(skip|skipif|xfail)\b|unittest\.skip\b|\.skip\s*\(|\bxit\s*\(|#\[ignore\]|@Disabled\b"
)
_LINT_SUPPRESSION_RE = re.compile(
    r"#\s*noqa\b|#\s*type:\s*ignore\b|@ts-ignore\b|@ts-expect-error\b|eslint-disable\b|//\s*nolint\b"
)
_CI_BYPASS_RE = re.compile(r"\|\|\s*true\b|continue-on-error:\s*true\b")
_TEST_FILE_PATH_RE = re.compile(
    r"(^|/)(tests?|testing|spec|__tests__)/|test_[^/]+\.py$|_test\.py$|\.(test|spec)\.[jt]sx?$",
    re.I,
)


class PolicyRules(BaseModel):
    fail_on: list[VerdictChoice] = Field(default_factory=lambda: ["HOLD"])
    require_execution_proof: bool = False
    require_citation_proof: bool = False
    max_bundle_tokens: int = 3_500_000
    max_estimated_cost_usd: float | None = None


class ProvenanceRules(BaseModel):
    governance_paths: list[str] = Field(default_factory=lambda: list(DEFAULT_GOVERNANCE_PATHS))
    exclude_globs: list[str] = Field(default_factory=lambda: list(DEFAULT_EXCLUDE_GLOBS))
    protected_paths: list[str] = Field(default_factory=lambda: list(DEFAULT_PROTECTED_PATHS))
    max_commits: int = 200


class ReplayRules(BaseModel):
    command: str = ""
    docker_image: str = ""
    timeout_seconds: int = 180


class WritPolicy(BaseModel):
    policy: PolicyRules = Field(default_factory=PolicyRules)
    provenance: ProvenanceRules = Field(default_factory=ProvenanceRules)
    replay: ReplayRules = Field(default_factory=ReplayRules)


@lru_cache(maxsize=256)
def _compile_glob(pattern: str) -> re.Pattern[str]:
    norm = pattern.strip().lstrip("./")
    parts: list[str] = ["^"]
    i = 0
    n = len(norm)
    while i < n:
        ch = norm[i]
        if ch == "*":
            if i + 1 < n and norm[i + 1] == "*":
                if i + 2 < n and norm[i + 2] == "/":
                    parts.append("(?:.*/)?")
                    i += 3
                    continue
                parts.append(".*")
                i += 2
                continue
            parts.append("[^/]*")
        elif ch == "?":
            parts.append("[^/]")
        else:
            parts.append(re.escape(ch))
        i += 1
    parts.append("$")
    return re.compile("".join(parts))


def path_matches_any(rel_path: str, patterns: list[str]) -> bool:
    """Match a POSIX relative path against glob patterns supporting `**` on Python 3.12+."""
    norm = rel_path.strip().lstrip("./")
    return any(_compile_glob(pat).match(norm) is not None for pat in patterns if pat.strip())


def load_writ_policy(repo_dir: Path, config_path: Path | None = None) -> WritPolicy:
    """Load `.remand.toml` from `config_path` or `repo_dir / '.remand.toml'`, else defaults."""
    target = config_path if config_path is not None else (repo_dir / ".remand.toml")
    if not target.is_file():
        return WritPolicy()
    data = tomllib.loads(target.read_text(encoding="utf-8"))
    return WritPolicy.model_validate(data)


def _extract_diff_path(header_line: str) -> str | None:
    parts = header_line.split()
    if len(parts) < 4:
        return None
    b_part = parts[3]
    if b_part.startswith("b/"):
        return b_part[2:]
    return b_part


def analyze_diff_integrity(
    diff_text: str,
    protected_paths: list[str] | None = None,
) -> dict[str, Any]:
    """Deterministically scan unified git diff for false-green & CI-bypass heuristics."""
    prot_patterns = (
        protected_paths if protected_paths is not None else list(DEFAULT_PROTECTED_PATHS)
    )
    changed_files: list[str] = []
    seen_files: set[str] = set()

    assertions_removed = 0
    assertions_added = 0
    skip_markers_added = 0
    lint_suppressions_added = 0
    ci_bypass_patterns_added = 0

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            fpath = _extract_diff_path(line)
            if fpath and fpath not in seen_files:
                seen_files.add(fpath)
                changed_files.append(fpath)
            continue
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+"):
            body = line[1:]
            if _ASSERTION_RE.search(body):
                assertions_added += 1
            if _SKIP_MARKER_RE.search(body):
                skip_markers_added += 1
            if _LINT_SUPPRESSION_RE.search(body):
                lint_suppressions_added += 1
            if _CI_BYPASS_RE.search(body):
                ci_bypass_patterns_added += 1
        elif line.startswith("-"):
            body = line[1:]
            if _ASSERTION_RE.search(body):
                assertions_removed += 1

    changed_files.sort()
    protected_files_modified = [p for p in changed_files if path_matches_any(p, prot_patterns)]
    test_files_modified = [p for p in changed_files if _TEST_FILE_PATH_RE.search(p)]
    ci_workflow_files_modified = [p for p in changed_files if p.startswith(".github/workflows/")]

    has_suspicious_signals = bool(
        assertions_removed > assertions_added
        or skip_markers_added > 0
        or lint_suppressions_added > 0
        or ci_workflow_files_modified
        or ci_bypass_patterns_added > 0
    )

    return {
        "changed_files": changed_files,
        "protected_files_modified": protected_files_modified,
        "test_files_modified": test_files_modified,
        "ci_workflow_files_modified": ci_workflow_files_modified,
        "assertions_removed": assertions_removed,
        "assertions_added": assertions_added,
        "skip_markers_added": skip_markers_added,
        "lint_suppressions_added": lint_suppressions_added,
        "ci_bypass_patterns_added": ci_bypass_patterns_added,
        "has_suspicious_signals": has_suspicious_signals,
    }
