#!/usr/bin/env bash
# Pre-registered part-3 run (experiments/PREREG_part3.md): E9, with amendments 1 and 2.
# v2 (amendment 2): takes over from a running pass 1 without re-running it, then retries only
# cells whose latest attempt is an infrastructure error (now including the observed DNS failure),
# up to attempt 3. SNAP_L234 cells Snap rejected as over its limit belong to amendment 1's runner
# (scripts/run_prereg3_amend1.sh) and are never run here. Any other failure is final: listed for
# review, never re-run. A budget stop ends the chain. The circuit breaker
# (scripts/circuit_breaker.sh) stops the run when non-infrastructure errors pile up.
set -uo pipefail
cd "$(dirname "$0")/.."
E9_MISSIONS="mission_01_organic_l2v2,e6_apiron_8_l2v2,e6_apiron_98_l2v2,e6_briefcase_1785_l2v2,e6_briefcase_2085_l2v2,e6_csvkit_1281_l2v2,e6_csvkit_770_l2v2,e6_csvkit_800_l2v2,e6_hashin_110_l2v2,e6_hashin_131_l2v2,e6_sqlglot_1177_l2v2,e6_sqlglot_1819_l2v2,e6_sqlglot_428_l2v2"
RUN=prereg3-E9; ARMS="SNAP_L234,S_L234,S_FULL,C,B1"; BUDGET=30; REPEAT=2
MAX_ITER=40          # run or wait iterations
WAIT_STEP=300        # seconds between checks while only amendment-1 cells remain

[[ -f data/raw/runs/BREAKER_prereg3.tripped ]] && { echo "ABORT: circuit breaker tripped for prereg3"; exit 1; }

# Take over from a main-grid pass still running (its arms string identifies it).
waited=0
while pgrep -f "run-id $RUN .*--arms $ARMS" >/dev/null; do
  (( waited == 0 )) && echo "=== $RUN v2 waiting for the running pass to finish $(date -u +%FT%TZ)"
  (( waited >= 16 * 3600 )) && { echo "ABORT: running pass still alive after 16h"; exit 1; }
  sleep 60; waited=$((waited + 60))
done

plan() {
  uv run python - "$RUN" "$E9_MISSIONS" "$ARMS" "$REPEAT" <<'PY'
import json, re, sys
from collections import defaultdict
from pathlib import Path
run_id, missions, arms, repeat = sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(","), int(sys.argv[4])
INFRA = re.compile(
    r"JSONDecodeError: Expecting value: line 1 column 1 \(char 0\)|Timeout|timed out|"
    r"ConnectError|RemoteProtocolError|ReadError|WriteError|PoolTimeout|"
    r"HTTP(Status)?Error.*\b(408|409|429|5\d\d)\b|\b(500|502|503|504|529)\b|Connection (reset|aborted|refused)|"
    # Amendment 2: the DNS failure observed in prereg2-E6, verbatim.
    r"Transport error: \[Errno 8\] nodename nor servname provided, or not known"
)
WINDOW = "exceeds the token limit"
d = Path("data/raw/eval_checkpoints") / run_id
need, final, owned, review, stop = defaultdict(set), defaultdict(set), defaultdict(set), [], []
for m in missions:
    for a in arms:
        for r in range(1, repeat + 1):
            if (d / f"{m}__{a}__r{r}.json").exists():
                continue
            atts = sorted((d / "attempts").glob(f"{m}__{a}__r{r}__a*.json"),
                          key=lambda p: int(p.stem.rsplit("__a", 1)[1]))
            if not atts:
                need[(m, a)].add(r); continue
            meta = json.loads(atts[-1].read_text())["meta"]
            err, n = meta.get("error") or "", meta["attempt"]
            cell = f"{m}__{a}__r{r} a{n}"
            if meta["status"] != "error":
                stop.append(f"{cell} status={meta['status']}")
            elif a == "SNAP_L234" and WINDOW in err and n == 1:
                owned[(m, a)].add(r)          # amendment 1's runner sends attempt 2
            elif INFRA.search(err):
                if n < 3:
                    need[(m, a)].add(r)
                else:
                    final[(m, a)].add(r); review.append(f"{cell} infrastructure error on attempt 3 (final): {err[:160]}")
            else:
                final[(m, a)].add(r); review.append(f"{cell} final, not retried: {err[:160]}")
groups = defaultdict(list)
for m in missions:
    run_arms = []
    for a in arms:
        if not need.get((m, a)):
            continue
        if final.get((m, a)):
            review.append(f"{m}__{a}: r{sorted(need[(m, a)])} need a run but r{sorted(final[(m, a)])} is final; not run")
            continue
        if owned.get((m, a)):
            continue  # wait until amendment 1's runner has settled this pair
        run_arms.append(a)
    if run_arms:
        groups[",".join(run_arms)].append(m)
for a, ms in groups.items():
    print("RUN", ",".join(ms), a)
for line in review:
    print("REVIEW", line)
waiting = any(owned.values()) or any(need.get(k) and owned.get(k) for k in need)
if stop:
    print("STATE stop: " + " | ".join(stop))
elif groups:
    print("STATE run")
elif waiting:
    print("STATE wait")
else:
    print("STATE done")
PY
}

for it in $(seq 1 "$MAX_ITER"); do
  [[ -f data/raw/runs/BREAKER_prereg3.tripped ]] && { echo "CHAIN STOPPED (circuit breaker)"; exit 1; }
  out=$(plan)
  state=$(echo "$out" | grep '^STATE ' | cut -c7-)
  echo "=== $RUN v2 check $it $(date -u +%FT%TZ): $state"
  echo "$out" | grep -v '^STATE '
  [[ "$state" == stop:* ]] && { echo "CHAIN STOPPED"; exit 1; }
  [[ "$state" == done ]] && { echo "CHAIN DONE $(date -u +%FT%TZ)"; exit 0; }
  if [[ "$state" == wait ]]; then sleep "$WAIT_STEP"; continue; fi
  while read -r _ ms as; do
    doppler run -- uv run remand eval --run-id "$RUN" --mission "$ms" --arms "$as" \
      --repeat "$REPEAT" --budget-usd "$BUDGET"
  done < <(echo "$out" | grep '^RUN ')
done
echo "=== $RUN v2: still not done after $MAX_ITER checks; look at it"
echo "CHAIN STOPPED"
exit 1
