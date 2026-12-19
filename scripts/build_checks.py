"""Rebuild the standalone /checks editorial page from checks_data.json."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data/public/analysis/prereg/prereg7-dec18/checks_data.json"
DEFAULT_OUTPUT = ROOT / "data/public/checks.html"
TEMPLATE_PATH = ROOT / "scripts/checks.template.html"
TRIAL_PATH = ROOT / "data/public/trial.html"


def extract_fonts(trial_html: str) -> str:
    """Extract the four embedded @font-face declarations from trial.html."""
    fonts = trial_html.split("<style>", 1)[1].split(":root {", 1)[0]
    if fonts.count("@font-face") != 4:
        raise ValueError(
            f"Expected 4 @font-face blocks in {TRIAL_PATH}, found {fonts.count('@font-face')}."
        )
    return fonts


def render_checks(
    data: object, *, template_path: Path = TEMPLATE_PATH, trial_path: Path = TRIAL_PATH
) -> str:
    """Render the standalone checks HTML with embedded fonts and escaped JSON."""
    fonts = extract_fonts(trial_path.read_text(encoding="utf-8"))
    template = template_path.read_text(encoding="utf-8")
    if "/*fonts*/" not in template or "__DATA__" not in template:
        raise ValueError(f"Template {template_path} is missing /*fonts*/ or __DATA__ placeholder.")
    payload = (
        json.dumps(data).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    )
    return template.replace("/*fonts*/", fonts, 1).replace("__DATA__", payload, 1)


def add_path_breakdown(data: dict, source: Path) -> None:
    """Derive the expandable file lists from the same public sets as verify_part7."""
    overlap = data.get("b2", {}).get("level3_overlap")
    if not overlap:
        return
    evidence = json.loads(source.read_text(encoding="utf-8"))
    by_id = {row["id"]: row for row in evidence["queries"]}
    for query in overlap["queries"]:
        row = by_id[query["id"]]
        target = set(row["ast_oracle_files"])
        full = set(row["savant_4m_files"])
        search = set(row["bm25_256k_files"])
        query["paths"] = {
            "Full record only": sorted((target & full) - search),
            "Search only": sorted((target & search) - full),
            "Missed by both": sorted(target - full - search),
            "Full record false positives": sorted(full - target),
            "Search false positives": sorted(search - target),
            "Both correct": sorted(target & full & search),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build standalone /checks HTML from JSON data.")
    parser.add_argument(
        "--input", type=Path, default=DEFAULT_INPUT, help="Path to checks_data.json."
    )
    parser.add_argument(
        "--output", type=Path, default=DEFAULT_OUTPUT, help="Path to write checks.html."
    )
    args = parser.parse_args()

    raw = args.input.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    add_path_breakdown(data, args.input.with_name("l3_path_overlap.json"))
    coverage_path = args.input.with_name("retrieval_coverage.json")
    if coverage_path.is_file():
        coverage = json.loads(coverage_path.read_text(encoding="utf-8"))
        data["retrieval_coverage"] = {
            key: coverage[key] for key in ("queries", "cases", "metadata")
        }
    rendered = render_checks(data).encode("utf-8")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(rendered)

    in_sha = hashlib.sha256(raw).hexdigest()
    out_sha = hashlib.sha256(rendered).hexdigest()
    print(f"input  {in_sha}  {args.input}")
    print(f"output {out_sha}  {args.output}")


if __name__ == "__main__":
    main()
