"""Offline verifier for checks_data.json and the rendered /checks HTML."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data/public/analysis/prereg/prereg7-dec18/checks_data.json"
DEFAULT_HTML = ROOT / "data/public/checks.html"
BUILDER = Path(__file__).resolve().with_name("build_checks.py")

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("subq_key", re.compile(r"subq_[A-Za-z0-9]")),
    ("ghp_token", re.compile(r"ghp_[A-Za-z0-9]")),
    ("github_pat", re.compile(r"github_pat_")),
    ("sk_key", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("bearer_token", re.compile(r"Bearer [A-Za-z0-9]")),
)


def _iter_pr_urls(obj: object, prefix: str = "") -> list[tuple[str, object]]:
    found: list[tuple[str, object]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else str(k)
            if k == "pr_url" and v is not None:
                found.append((path, v))
            else:
                found.extend(_iter_pr_urls(v, path))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            found.extend(_iter_pr_urls(item, f"{prefix}[{i}]"))
    return found


def _check_unique_prs(items: list[dict[str, object]], label: str, errors: list[str]) -> None:
    seen_pr: set[tuple[object, object]] = set()
    seen_slot: set[str] = set()
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"{label}[{i}] is not an object")
            continue
        key = (item.get("repo"), item.get("pr_number"))
        if key[0] is not None and key[1] is not None:
            if key in seen_pr:
                errors.append(f"duplicate (repo, pr_number) {key!r} in {label}")
            seen_pr.add(key)
        slot = item.get("slot")
        if slot:
            slot_str = str(slot)
            if slot_str in seen_slot:
                errors.append(f"duplicate slot {slot_str!r} in {label}")
            seen_slot.add(slot_str)


def _check_secrets(text: str, label: str, errors: list[str]) -> None:
    for name, pattern in SECRET_PATTERNS:
        match = pattern.search(text)
        if match:
            errors.append(
                f"secret-shaped pattern {name!r} matched in {label} at offset {match.start()}"
            )


def verify(input_path: Path, html_path: Path | None) -> tuple[list[tuple[str, bool, str]], bool]:
    checks: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        checks.append((name, ok, detail))

    try:
        raw_bytes = input_path.read_bytes()
        raw_text = raw_bytes.decode("utf-8")
        data = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        record("json_parse", False, f"failed to read/parse {input_path}: {exc}")
        return checks, False
    record("json_parse", True, f"parsed {len(raw_bytes)} bytes")

    if not isinstance(data, dict):
        record("schema_version", False, "top-level JSON value must be an object")
        return checks, False

    sv = data.get("schema_version")
    record("schema_version", sv == "1.0", f"schema_version={sv!r}")

    # B1 checks
    b1 = data.get("b1") or {}
    if not isinstance(b1, dict):
        record("b1_shape", False, "b1 must be an object")
        b1 = {}
    featured = b1.get("featured_slots") or []
    all_prs = b1.get("all_prs") or []

    dup_errors: list[str] = []
    if isinstance(featured, list):
        _check_unique_prs(featured, "b1.featured_slots", dup_errors)
    else:
        dup_errors.append("b1.featured_slots must be a list")
    if isinstance(all_prs, list):
        _check_unique_prs(all_prs, "b1.all_prs", dup_errors)
    else:
        dup_errors.append("b1.all_prs must be a list")
    record(
        "b1_uniqueness",
        not dup_errors,
        "; ".join(dup_errors) if dup_errors else "no duplicate PRs or slots",
    )

    if b1 and ("pr_count" in b1 or all_prs):
        pr_count = b1.get("pr_count")
        expected_len = len(all_prs) if isinstance(all_prs, list) else -1
        ok = (
            isinstance(pr_count, int)
            and not isinstance(pr_count, bool)
            and pr_count == expected_len
        )
        record("b1_pr_count", ok, f"pr_count={pr_count!r}, len(all_prs)={expected_len}")
    else:
        record("b1_pr_count", True, "b1 empty (skipped)")

    if b1 and ("confirmed_probes" in b1 or all_prs or featured):
        source = all_prs if (isinstance(all_prs, list) and all_prs) else featured

        def _probe_status(item: dict[str, object]) -> str:
            full_arm = item.get("full_arm")
            if isinstance(full_arm, dict) and full_arm.get("probe_status"):
                return str(full_arm.get("probe_status", "")).upper()
            return str(item.get("probe_status", "")).upper()

        actual = sum(
            1
            for item in (source if isinstance(source, list) else [])
            if isinstance(item, dict) and _probe_status(item) == "CONFIRMED_PROBE"
        )
        declared = b1.get("confirmed_probes")
        ok = isinstance(declared, int) and not isinstance(declared, bool) and declared == actual
        src_name = "all_prs" if (isinstance(all_prs, list) and all_prs) else "featured_slots"
        record("b1_confirmed_probes", ok, f"declared={declared!r}, actual={actual} ({src_name})")
    else:
        record("b1_confirmed_probes", True, "b1 empty (skipped)")

    # B2 peak_prompt_tokens
    b2 = data.get("b2") or {}
    if not isinstance(b2, dict):
        record("b2_peak_tokens", False, "b2 must be an object")
    else:
        calls = b2.get("calls") or []
        if isinstance(calls, list) and calls:
            token_vals = [c.get("prompt_tokens") for c in calls if isinstance(c, dict)]
            if any(not isinstance(v, int) or isinstance(v, bool) for v in token_vals):
                record(
                    "b2_peak_tokens", False, "every b2.calls entry must have integer prompt_tokens"
                )
            else:
                peak = max(token_vals)
                declared_peak = b2.get("peak_prompt_tokens")
                record(
                    "b2_peak_tokens",
                    declared_peak == peak,
                    f"declared={declared_peak!r}, max(calls)={peak}",
                )
        else:
            record("b2_peak_tokens", True, "no b2.calls (skipped)")

    # B3 net_lift
    b3 = data.get("b3") or {}
    if not isinstance(b3, dict):
        record("b3_net_lift", False, "b3 must be an object")
    else:
        cases = b3.get("cases") if "cases" in b3 else b3.get("rows", [])
        if not isinstance(cases, list):
            record("b3_net_lift", False, "b3.cases must be a list")
        elif not cases:
            record("b3_net_lift", True, "no b3 cases (skipped)")
        else:
            lift_errors: list[str] = []
            for i, row in enumerate(cases):
                if not isinstance(row, dict):
                    lift_errors.append(f"case[{i}] is not an object")
                    continue
                cs, cc = row.get("cited_supported"), row.get("cited_count")
                fp, tc = row.get("control_fp"), row.get("control_count")
                nl = row.get("net_lift")
                nums = (cs, cc, fp, tc, nl)
                if any(not isinstance(v, (int, float)) or isinstance(v, bool) for v in nums):
                    lift_errors.append(f"case[{i}] has non-numeric lift fields")
                    continue
                if cc <= 0 or tc <= 0:
                    lift_errors.append(f"case[{i}] has non-positive denominator ({cc}, {tc})")
                    continue
                expected = (cs / cc) - (fp / tc)
                if abs(nl - expected) > 0.02:
                    cid = row.get("case_id") or row.get("case") or f"#{i}"
                    lift_errors.append(f"{cid}: net_lift={nl:.4f} vs expected {expected:.4f}")
            record(
                "b3_net_lift",
                not lift_errors,
                "; ".join(lift_errors) if lift_errors else f"{len(cases)} case(s) within 0.02",
            )

    # Secrets scan (JSON)
    sec_errors: list[str] = []
    _check_secrets(raw_text, str(input_path), sec_errors)
    record("secrets_json", not sec_errors, "; ".join(sec_errors) if sec_errors else "none matched")

    # pr_url check
    urls = _iter_pr_urls(data)
    bad_urls = [
        f"{path}={val!r}"
        for path, val in urls
        if not (isinstance(val, str) and val.startswith("https://github.com/"))
    ]
    record(
        "pr_urls",
        not bad_urls,
        "; ".join(bad_urls)
        if bad_urls
        else f"{len(urls)} pr_url(s) start with https://github.com/",
    )

    # HTML byte-for-byte check
    if html_path is not None and html_path.exists():
        with TemporaryDirectory() as tmpdir:
            rebuilt = Path(tmpdir) / "checks.html"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(BUILDER),
                    "--input",
                    str(input_path),
                    "--output",
                    str(rebuilt),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                record(
                    "html_match",
                    False,
                    f"build_checks.py exited {proc.returncode}: {proc.stderr.strip()}",
                )
            else:
                want = rebuilt.read_bytes()
                got = html_path.read_bytes()
                if want == got:
                    digest = hashlib.sha256(got).hexdigest()[:12]
                    record(
                        "html_match",
                        True,
                        f"byte-for-byte match ({len(got)} bytes, sha256 {digest}...)",
                    )
                else:
                    record(
                        "html_match",
                        False,
                        f"mismatch: {html_path} is {len(got)} bytes vs rebuilt {len(want)} bytes",
                    )
    else:
        record("html_match", html_path is None, f"{html_path} absent")

    all_ok = all(ok for _, ok, _ in checks)
    return checks, all_ok


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify checks_data.json and rendered checks HTML."
    )
    parser.add_argument(
        "--input", type=Path, default=DEFAULT_INPUT, help="Path to checks_data.json."
    )
    parser.add_argument(
        "--html", type=Path, default=DEFAULT_HTML, help="Path to rendered checks.html."
    )
    args = parser.parse_args()

    checks, all_ok = verify(args.input, args.html)
    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {name:<22} {detail}")
    print(f"{passed} of {len(checks)} passed.")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
