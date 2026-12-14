#!/usr/bin/env bash
# Circuit breaker for the prereg2, prereg3 and prereg4 runs (rule in docs/EXPERIMENT_LEDGER.md).
# Counts only attempts that finish after the breaker is armed. Per family it trips when, in any
# one run, failures that are not infrastructure errors reach more than 5 distinct cells, or 3 in a
# row (consecutive finished attempts ordered by finish time; ok attempts break the streak,
# infrastructure errors neither count nor break it). A first-attempt Snap window rejection
# (SNAP_L234/C_L234, "exceeds the token limit") is declared in the amendments and ignored.
# On a trip: kill that family's chain scripts (no new calls start), SIGSTOP its running
# `remand eval` processes (nothing in flight is lost), write data/raw/runs/BREAKER_<family>.tripped
# and append a line to docs/EXPERIMENT_LEDGER.md. A person decides what happens next.
# Usage: scripts/circuit_breaker.sh [armed-at ISO time, default now] [families, default: prereg2 prereg3]
set -uo pipefail
cd "$(dirname "$0")/.."
ARMED="${1:-$(date -u +%FT%TZ)}"
shift || true
FAMILIES="${*:-prereg2 prereg3}"
LOG=data/raw/runs/circuit_breaker.log
echo "$(date -u +%FT%TZ) armed at $ARMED for $FAMILIES" >>"$LOG"
idle=0
while true; do
  for fam in $FAMILIES; do
    flag="data/raw/runs/BREAKER_${fam}.tripped"
    [[ -f "$flag" ]] && continue
    case $fam in
      prereg2) runs="prereg2-E6 prereg2-E4b prereg2-E8" ;;
      prereg3) runs="prereg3-E9" ;;
      prereg4) runs="prereg4-rep" ;;
      prereg5) runs="prereg5-e10" ;;
      *) echo "unknown family $fam" >>"$LOG"; continue ;;
    esac
    verdict=$(uv run python - "$ARMED" $runs <<'PY'
import json, re, sys
from pathlib import Path
armed, runs = sys.argv[1], sys.argv[2:]
INFRA = re.compile(
    r"JSONDecodeError: Expecting value: line 1 column 1 \(char 0\)|Timeout|timed out|"
    r"ConnectError|RemoteProtocolError|ReadError|WriteError|PoolTimeout|"
    r"HTTP(Status)?Error.*\b(408|409|429|5\d\d)\b|\b(500|502|503|504|529)\b|Connection (reset|aborted|refused)|"
    r"Transport error: \[Errno 8\] nodename nor servname provided, or not known"
)
for run in runs:
    d = Path("data/raw/eval_checkpoints") / run
    if not d.exists():
        continue
    events = []
    for p in list(d.glob("*__r*.json")) + list((d / "attempts").glob("*.json")):
        if "__stage_" in p.name:
            continue
        try:
            meta = json.loads(p.read_text())["meta"]
        except Exception:
            continue
        fin = meta.get("finished_at") or ""
        if fin < armed:
            continue
        cell = f"{meta['mission_id']}__{meta['arm']}__r{meta['repeat']}"
        if meta["status"] == "ok":
            events.append((fin, "ok", cell, ""))
        elif meta["status"] == "error":
            err = meta.get("error") or ""
            if meta["arm"] in ("SNAP_L234", "C_L234") and "exceeds the token limit" in err and meta["attempt"] == 1:
                continue  # declared: a first-attempt window rejection is covered by the amendments' re-send
            events.append((fin, "infra" if INFRA.search(err) else "bad", cell, err[:120]))
    events.sort()
    bad_cells = sorted({c for _, k, c, _ in events if k == "bad"})
    streak, best = 0, 0
    for _, k, _, _ in events:
        if k == "bad":
            streak += 1; best = max(best, streak)
        elif k == "ok":
            streak = 0
    if len(bad_cells) > 5 or best >= 3:
        last = [f"{c}: {e}" for _, k, c, e in events if k == "bad"][-3:]
        print(f"TRIP {run}: {len(bad_cells)} non-infrastructure error cells, longest streak {best}; last: " + " | ".join(last))
        break
else:
    print("OK")
PY
)
    if [[ "$verdict" == TRIP* ]]; then
      now=$(date -u +%FT%TZ)
      case $fam in
        prereg2) pkill -f "scripts/run_prereg2.sh|scripts/run_prereg2_amend1.sh" ;;
        prereg3) pkill -f "scripts/run_prereg3.sh|scripts/run_prereg3_amend1.sh|scripts/watch_e9_429.sh" ;;
        prereg4) pkill -f "scripts/run_prereg4.sh|scripts/watch_prereg4_429.sh" ;;
        prereg5) pkill -f "scripts/run_prereg5.sh|scripts/watch_prereg5_429.sh" ;;
      esac
      pids=$(pgrep -f "run-id ${fam}-")
      [[ -n "$pids" ]] && kill -STOP $pids
      echo "$now $verdict" >"$flag"
      echo "$now $fam TRIPPED: $verdict; chains killed, eval pids paused: ${pids//$'\n'/ }" >>"$LOG"
      printf '\n- **Circuit breaker tripped, %s, %s.** %s The chains were stopped, and the running eval processes (pids %s) were paused with SIGSTOP. A person decides whether to resume them (`kill -CONT`) or end them.\n' \
        "$now" "$fam" "$verdict" "${pids//$'\n'/ }" >>docs/EXPERIMENT_LEDGER.md
    fi
  done
  if pgrep -f "run_prereg[2345]|run-id prereg" >/dev/null; then idle=0; else idle=$((idle + 1)); fi
  (( idle >= 15 )) && { echo "$(date -u +%FT%TZ) no prereg processes for 15 min; breaker exits" >>"$LOG"; exit 0; }
  sleep 60
done
