#!/usr/bin/env bash
# Pre-registered part-2 runs (experiments/PREREG_part2.md), one at a time: E6, then E4b, then E8.
# Retry policy: a cell is re-run only when every failed attempt in the run is an infrastructure
# error (see INFRA below). Every such cell is retried, whatever the other results show, up to
# MAX_PASSES passes in all. All attempts stay on disk and in eval_results.json. Any other error
# (or a budget stop) ends the chain for a person to look at.
set -uo pipefail
cd "$(dirname "$0")/.."

MAX_PASSES=3
E6_MISSIONS="e6_apiron_8,e6_apiron_98,e6_briefcase_1785,e6_briefcase_2085,e6_csvkit_1281,e6_csvkit_770,e6_csvkit_800,e6_hashin_110,e6_hashin_131,e6_sqlglot_1177,e6_sqlglot_1819,e6_sqlglot_428"
E8_MISSIONS="mission_02_flip_v2__e8_removed,mission_02_flip_v2__e8_provisional,mission_02_flip_v2__e8_contradict,mission_03_multihop_flip_v2__e8_removed,mission_03_multihop_flip_v2__e8_provisional,mission_03_multihop_flip_v2__e8_contradict,mission_05_sqlglot_flip_v2__e8_removed,mission_05_sqlglot_flip_v2__e8_provisional,mission_05_sqlglot_flip_v2__e8_contradict"

# run_id | missions | arms | budget
RUNS=(
  "prereg2-E6|$E6_MISSIONS|A,B0,B1,SNAP_L234,S_L234,S_FULL,C,C_L234,C_NEEDLE|25"
  "prereg2-E4b|mission_01_organic,mission_04_sqlglot_organic|C_NEEDLE|2"
  "prereg2-E8|$E8_MISSIONS|C,SNAP_L234|6"
)

# Prints "retry" when failed cells remain and all their latest errors are infrastructure errors,
# "done" when no cell lacks an ok result, "stop: ..." otherwise.
check() {
  uv run python - "$1" <<'PY'
import json, re, sys
from pathlib import Path
INFRA = re.compile(
    r"JSONDecodeError: Expecting value: line 1 column 1 \(char 0\)|Timeout|timed out|"
    r"ConnectError|RemoteProtocolError|ReadError|WriteError|PoolTimeout|"
    r"HTTP(Status)?Error.*\b(408|409|429|5\d\d)\b|\b(500|502|503|504|529)\b|Connection (reset|aborted|refused)"
)
run_dir = Path("data/raw/eval_checkpoints") / sys.argv[1]
ok = {p.name.rsplit(".", 1)[0] for p in run_dir.glob("*__r*.json")}
latest = {}
for p in sorted((run_dir / "attempts").glob("*.json")):
    meta = json.loads(p.read_text())["meta"]
    cell = f"{meta['mission_id']}__{meta['arm']}__r{meta['repeat']}"
    if cell in ok:
        continue
    if cell not in latest or meta["attempt"] > latest[cell]["attempt"]:
        latest[cell] = meta
if not latest:
    print("done")
elif any(m["status"] != "error" for m in latest.values()):
    print("stop: aborted (budget) cells: " + ",".join(c for c, m in latest.items() if m["status"] != "error"))
else:
    bad = [f"{c}: {m['error']}" for c, m in latest.items() if not INFRA.search(m["error"] or "")]
    print("stop: non-infrastructure errors: " + " | ".join(bad) if bad else "retry")
PY
}

for spec in "${RUNS[@]}"; do
  IFS='|' read -r run_id missions arms budget <<<"$spec"
  for pass in $(seq 1 "$MAX_PASSES"); do
    echo "=== $run_id pass $pass $(date -u +%FT%TZ)"
    doppler run -- uv run remand eval --run-id "$run_id" --mission "$missions" --arms "$arms" \
      --repeat 3 --budget-usd "$budget"
    state=$(check "$run_id")
    echo "=== $run_id after pass $pass: $state"
    [[ "$state" == "done" ]] && break
    [[ "$state" == stop:* ]] && { echo "CHAIN STOPPED"; exit 1; }
  done
  [[ "$state" == "done" ]] || echo "=== $run_id: infrastructure errors remain after $MAX_PASSES passes"
done
echo "CHAIN DONE $(date -u +%FT%TZ)"
