#!/usr/bin/env python3
"""Score the two recorded S6 cases against a caller-selected requirement.

Exit 0: both pass; 1: a valid case fails; 2: invalid input or arguments.
This example caller requirement does not establish upstream guarantees.
"""

import argparse
import json
import re
import sys
from urllib.parse import urlsplit

CASES = {"HTTP/1.0 no Host", "HTTP/1.0 with Host"}


def score(stream, criterion):
    rows = []
    seen = set()
    for number, line in enumerate(stream, 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError(f"line {number}: expected an object")
        case = row.get("case")
        if not isinstance(case, str) or case not in CASES or case in seen:
            raise ValueError(f"line {number}: unknown or duplicate case")
        status, url = row.get("status"), row.get("url")
        if not isinstance(status, str) or not re.fullmatch(r"HTTP/1\.[01] [1-5][0-9]{2}(?: [^\r\n]*)?", status):
            raise ValueError(f"line {number}: expected an HTTP/1.x status line")
        if not isinstance(url, str) or not url:
            raise ValueError(f"line {number}: expected a nonempty URL string")
        status_ok = status.split()[1] == "200"
        try:
            parsed = urlsplit(url)
            url_ok = bool(parsed.scheme == "http" and parsed.hostname and parsed.path == "/inspect")
            # Accessing port also rejects malformed authorities such as :None.
            parsed.port
            url_ok = url_ok and not any(c.isspace() or ord(c) < 32 for c in url)
        except ValueError:
            url_ok = False
        passed = status_ok and (criterion == "status" or url_ok)
        rows.append((case, passed, url))
        seen.add(case)
    if seen != CASES:
        raise ValueError("expected exactly one record for each S6 case")
    for case, passed, url in rows:
        print(f"{case} | {criterion} {'PASS' if passed else 'FAIL'} | {url}")
    return 0 if all(passed for _, passed, _ in rows) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--criterion", required=True, choices=("status", "url"))
    parser.add_argument("records", nargs="?", default="-", help="JSONL path, or - for stdin")
    args = parser.parse_args()
    try:
        if args.records == "-":
            return score(sys.stdin, args.criterion)
        with open(args.records, encoding="utf-8") as stream:
            return score(stream, args.criterion)
    except (ValueError, OSError, UnicodeError) as exc:
        print(f"invalid input: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
