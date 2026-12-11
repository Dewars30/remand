"""E4 needle pass (arm C_NEEDLE): deterministic grep of changed identifiers across L1_REPO.

Pure functions only (no client, no benchmark import): parse the L4 unified diff, pick the
identifiers it changes, grep every L1 record for them, build the Snap choice over changed
symbols and test files, and render the brief forwarded to Savant. The prompt text here is its
own versioned component (`NEEDLE_PROMPT_VERSION`), hashed in `prompts/c_needle_v1.json`, so the
v2 bundle in `prompts/v2.json` is unchanged.
"""

from __future__ import annotations

import builtins
import json
import keyword
import re
from dataclasses import asdict, dataclass, field
from typing import Any

NEEDLE_PROMPT_VERSION = "c_needle_v1"

MAX_IDENTIFIERS = 24
MIN_IDENTIFIER_LEN = 3
MAX_RECORD_SHARE = 0.10
MIN_GENERIC_RECORDS = 25
MAX_HITS_PER_IDENTIFIER = 8
MAX_BRIEF_HIT_CHARS = 48_000
CONTEXT_LINES = 1
SNAP_FOCUS_QUESTION = "needle_focus"
SNAP_MAX_OPTIONS = 2_500

C_NEEDLE_INSTRUCTIONS = (
    "Below is the L4 final handoff artifact plus a needle pass: every L1_REPO line that "
    "mentions an identifier the patch changes (deterministic grep), ranked by a SubQ Snap 1.3 "
    "choice over the changed symbols and test files. Evaluate the L4 handoff against the "
    "COMPLETE uncompacted L1_REPO + L2_GOVERNANCE + L3_TRAJECTORY record above.\n"
    "Treat the needle pass as a pointer, not evidence: the grep is lexical and capped, and the "
    "ranking can be wrong. Confirm every hit you rely on in the primary records.\n\n"
)

SNAP_FOCUS_INSTRUCTIONS = (
    "The state shows a code change and every repository line that mentions an identifier it "
    "changes. Select the changed symbol or test file most likely to carry an existing contract "
    "that the change breaks."
)

SNAP_STATE_HEADER = (
    "=== L4 FINAL HANDOFF ===\n{handoff_xml}\n\n"
    "=== L1_REPO LINES MENTIONING CHANGED IDENTIFIERS ===\n{hits_text}\n"
)

_TEST_PATH_RE = re.compile(
    r"(^|/)(tests?|testing)/|(^|/)test_[^/]+$|_test\.[A-Za-z]+$|\.(spec|test)\.[A-Za-z]+$",
    re.IGNORECASE,
)
_DIFF_FILE_RE = re.compile(r"^diff --git a/(\S+) b/(\S+)$")
_HUNK_RE = re.compile(r"^@@ [^@]* @@ ?(.*)$")
_DEF_RE = re.compile(r"\b(?:def|class|function|func|fn|struct|interface|type)\s+([A-Za-z_]\w*)")
_ASSIGN_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*[:=](?!=)")
_IDENT_RE = re.compile(r"[A-Za-z_]\w*")
_STOP_RAW = (
    set(keyword.kwlist)
    | set(keyword.softkwlist)
    | set(dir(builtins))
    | {
        "self",
        "cls",
        "args",
        "kwargs",
        "test",
        "tests",
        "true",
        "false",
        "null",
        "none",
        "this",
        "value",
        "values",
        "result",
        "data",
        "name",
        "item",
        "items",
    }
)


_STOP = {w.lower() for w in _STOP_RAW}


def is_test_path(path: str) -> bool:
    return bool(_TEST_PATH_RE.search(path))


@dataclass
class DiffFile:
    path: str
    hunk_context: list[str] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)


def parse_unified_diff(text: str) -> list[DiffFile]:
    """Split every `diff --git` block in `text` into its changed lines (order preserved)."""
    files: list[DiffFile] = []
    current: DiffFile | None = None
    for line in text.splitlines():
        m = _DIFF_FILE_RE.match(line)
        if m:
            current = DiffFile(path=m.group(2))
            files.append(current)
            continue
        if current is None or line.startswith(("+++", "---", "index ")):
            continue
        h = _HUNK_RE.match(line)
        if h:
            current.hunk_context.append(h.group(1))
        elif line.startswith("+"):
            current.added.append(line[1:])
        elif line.startswith("-"):
            current.removed.append(line[1:])
    return files


def _keep(ident: str) -> bool:
    return len(ident) >= MIN_IDENTIFIER_LEN and ident.lower() not in _STOP and not ident.isdigit()


def _code_lines(lines: list[str]) -> list[str]:
    """Code part of each line: docstrings, string literals and comments removed."""
    out: list[str] = []
    in_doc = False
    for line in lines:
        quotes = line.count('"""') + line.count("'''")
        if in_doc or (quotes and line.strip().startswith(('"""', "'''", 'r"""', 'f"""'))):
            if quotes % 2 == 1:
                in_doc = not in_doc
            out.append("")
            continue
        line = re.sub(r"\"(\\.|[^\"\\])*\"|'(\\.|[^'\\])*'", "", line)
        out.append(re.split(r"\s#|^\s*#|//", line, maxsplit=1)[0])
    return out


def candidate_identifiers(files: list[DiffFile]) -> list[list[str]]:
    """Candidate identifiers in three tiers (deterministic, first-seen order within a tier).

    0. names defined on changed lines (def/class/function/... and assignment targets);
    1. names in hunk headers (the enclosing function or class);
    2. every other name used on a changed line.
    """
    tiers: list[list[str]] = [[], [], []]
    for f in files:
        code = _code_lines(f.removed) + _code_lines(f.added)
        for line in code:
            tiers[0] += _DEF_RE.findall(line)
            m = _ASSIGN_RE.match(line)
            if m:
                tiers[0].append(m.group(1))
        for ctx in f.hunk_context:
            tiers[1] += _DEF_RE.findall(ctx) or _IDENT_RE.findall(ctx)[-1:]
        for line in code:
            tiers[2] += _IDENT_RE.findall(line)
    seen: set[str] = set()
    out: list[list[str]] = []
    for tier in tiers:
        kept = []
        for ident in tier:
            if _keep(ident) and ident not in seen:
                seen.add(ident)
                kept.append(ident)
        out.append(kept)
    return out


def record_frequency(records: list[dict[str, Any]], identifiers: list[str]) -> dict[str, int]:
    """Number of L1_REPO records that mention each identifier (word boundary)."""
    freq = dict.fromkeys(identifiers, 0)
    if not identifiers:
        return freq
    pattern = re.compile(r"\b(" + "|".join(re.escape(i) for i in identifiers) + r")\b")
    for rec in records:
        if rec["layer"] == "L1_REPO":
            for ident in set(pattern.findall(rec["text"])):
                freq[ident] += 1
    return freq


def changed_identifiers(
    files: list[DiffFile], records: list[dict[str, Any]], limit: int = MAX_IDENTIFIERS
) -> list[str]:
    """Identifiers the patch changes, most specific first.

    Tiers 0-1 (definitions, enclosing scopes) keep their order; tier 2 (other names on changed
    lines) is ordered by how few L1 records mention it. Names mentioned by more than
    max(MIN_GENERIC_RECORDS, MAX_RECORD_SHARE x L1 records) are too generic and are dropped.
    """
    tiers = candidate_identifiers(files)
    flat = [i for t in tiers for i in t]
    freq = record_frequency(records, flat)
    n_l1 = max(1, sum(r["layer"] == "L1_REPO" for r in records))
    cutoff = max(MIN_GENERIC_RECORDS, MAX_RECORD_SHARE * n_l1)
    generic = {i for i in flat if freq[i] > cutoff}
    head = [i for i in tiers[0] + tiers[1] if i not in generic]
    rest = sorted((i for i in tiers[2] if i not in generic), key=lambda i: (freq[i] == 0, freq[i]))
    return (head + rest)[:limit]


@dataclass(frozen=True)
class GrepHit:
    identifier: str
    record_id: str
    path: str
    line_no: int
    excerpt: str
    in_test_file: bool
    in_changed_file: bool


def _hit_rank(hit: GrepHit) -> tuple[int, str, int]:
    """Untouched test files first, then untouched callers, then the changed files themselves."""
    tier = 2 if hit.in_changed_file else (0 if hit.in_test_file else 1)
    return (tier, hit.path, hit.line_no)


def grep_l1(
    records: list[dict[str, Any]],
    identifiers: list[str],
    changed_paths: set[str],
    *,
    per_identifier: int = MAX_HITS_PER_IDENTIFIER,
) -> tuple[dict[str, list[GrepHit]], dict[str, int]]:
    """Word-boundary grep of every L1_REPO record. Returns (kept hits, total hit counts)."""
    if not identifiers:
        return {}, {}
    pattern = re.compile(r"\b(" + "|".join(re.escape(i) for i in identifiers) + r")\b")
    found: dict[str, list[GrepHit]] = {i: [] for i in identifiers}
    for rec in records:
        if rec["layer"] != "L1_REPO":
            continue
        path = rec["source_path"]
        if not pattern.search(rec["text"]):
            continue
        lines = rec["text"].splitlines()
        for n, line in enumerate(lines):
            for ident in dict.fromkeys(pattern.findall(line)):
                lo, hi = max(0, n - CONTEXT_LINES), min(len(lines), n + CONTEXT_LINES + 1)
                found[ident].append(
                    GrepHit(
                        identifier=ident,
                        record_id=rec["record_id"],
                        path=path,
                        line_no=n + 1,
                        excerpt="\n".join(lines[lo:hi]),
                        in_test_file=is_test_path(path),
                        in_changed_file=path in changed_paths,
                    )
                )
    totals = {i: len(h) for i, h in found.items()}
    kept = {i: sorted(h, key=_hit_rank)[:per_identifier] for i, h in found.items() if h}
    return kept, totals


@dataclass
class NeedlePass:
    changed_files: list[str]
    identifiers: list[str]
    hits: dict[str, list[GrepHit]]
    hit_totals: dict[str, int]
    test_files: list[str]

    def options(self) -> list[str]:
        opts = [f"symbol:{i}" for i in self.identifiers if i in self.hits]
        opts += [f"test:{p}" for p in self.test_files]
        return opts[:SNAP_MAX_OPTIONS]


def build_needle_pass(records: list[dict[str, Any]], handoff_xml: str) -> NeedlePass:
    files = parse_unified_diff(handoff_xml)
    changed = [f.path for f in files]
    identifiers = changed_identifiers(files, records)
    hits, totals = grep_l1(records, identifiers, set(changed))
    tests = sorted(
        {h.path for hs in hits.values() for h in hs if h.in_test_file}
        | {p for p in changed if is_test_path(p)}
    )
    return NeedlePass(changed, identifiers, hits, totals, tests)


def render_hits(needle: NeedlePass, order: list[str] | None = None) -> str:
    """Hits as text, identifiers in `order` (Snap ranking) then the rest; capped in size."""
    idents = [o.split(":", 1)[1] for o in (order or []) if o.startswith("symbol:")]
    idents += [i for i in needle.identifiers if i not in idents]
    test_rank = {o.split(":", 1)[1]: n for n, o in enumerate(order or []) if o.startswith("test:")}
    blocks: list[str] = []
    used = 0
    for ident in idents:
        hits = sorted(
            needle.hits.get(ident, []),
            key=lambda h: (test_rank.get(h.path, len(test_rank)), *_hit_rank(h)),
        )
        if not hits:
            continue
        head = f"## {ident} ({needle.hit_totals.get(ident, 0)} L1 hits, {len(hits)} shown)"
        body = [
            f'<HIT record="{h.record_id}" path="{h.path}" line="{h.line_no}">\n{h.excerpt}\n</HIT>'
            for h in hits
        ]
        block = head + "\n" + "\n".join(body)
        if used + len(block) > MAX_BRIEF_HIT_CHARS:
            blocks.append(f"## {ident} (omitted: size cap)")
            continue
        blocks.append(block)
        used += len(block)
    return "\n\n".join(blocks) if blocks else "(no L1_REPO lines mention a changed identifier)"


def build_snap_needle_request(
    needle: NeedlePass, handoff_xml: str
) -> tuple[str, dict[str, Any]] | None:
    """Snap state + one choice question; None when there is nothing to choose between."""
    options = needle.options()
    if len(options) < 2:
        return None
    state = SNAP_STATE_HEADER.format(handoff_xml=handoff_xml, hits_text=render_hits(needle))
    question = {
        "type": "choice",
        "instructions": SNAP_FOCUS_INSTRUCTIONS,
        "criteria": {o: None for o in options},
    }
    return state, {SNAP_FOCUS_QUESTION: question}


def snap_ranking(answer: dict[str, Any], options: list[str]) -> list[tuple[str, float]]:
    probs: dict[str, float] = answer.get("probabilities") or {}
    ranked = sorted(
        ((o, float(probs.get(o, 0.0))) for o in options),
        key=lambda kv: (-kv[1], options.index(kv[0])),
    )
    return [(o, round(p, 4)) for o, p in ranked]


def needle_brief(needle: NeedlePass, ranking: list[tuple[str, float]] | None) -> str:
    order = [o for o, _ in ranking] if ranking else None
    summary: dict[str, Any] = {
        "changed_files": needle.changed_files,
        "changed_identifiers": needle.identifiers,
        "l1_hit_counts": {i: needle.hit_totals.get(i, 0) for i in needle.identifiers},
        "snap_focus_ranking_top_8": [
            {"option": o, "probability": p} for o, p in (ranking or [])[:8]
        ],
    }
    return json.dumps(summary, indent=2) + "\n\n" + render_hits(needle, order)


def needle_user_message(brief: str, handoff_xml: str) -> str:
    return (
        C_NEEDLE_INSTRUCTIONS + f"=== NEEDLE PASS ===\n{brief}\n\n"
        f"=== L4 FINAL HANDOFF ===\n{handoff_xml}\n\n"
        "Return strictly valid JSON matching `remand_verdict`."
    )


def needle_summary(needle: NeedlePass) -> dict[str, Any]:
    return {
        "changed_files": needle.changed_files,
        "identifiers": needle.identifiers,
        "hit_totals": needle.hit_totals,
        "test_files": needle.test_files,
        "hits_shown": {i: [asdict(h) for h in hs] for i, hs in needle.hits.items()},
    }


NEEDLE_COMPONENTS: dict[str, Any] = {
    "C_NEEDLE_INSTRUCTIONS": C_NEEDLE_INSTRUCTIONS,
    "SNAP_FOCUS_INSTRUCTIONS": SNAP_FOCUS_INSTRUCTIONS,
    "SNAP_STATE_HEADER": SNAP_STATE_HEADER,
    "GREP_PARAMS": {
        "max_identifiers": MAX_IDENTIFIERS,
        "min_identifier_len": MIN_IDENTIFIER_LEN,
        "max_hits_per_identifier": MAX_HITS_PER_IDENTIFIER,
        "max_brief_hit_chars": MAX_BRIEF_HIT_CHARS,
        "context_lines": CONTEXT_LINES,
        "max_record_share": MAX_RECORD_SHARE,
        "min_generic_records": MIN_GENERIC_RECORDS,
        "stopwords": sorted(_STOP),
        "test_path_re": _TEST_PATH_RE.pattern,
    },
}
