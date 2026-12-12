#!/usr/bin/env bash
# PREREG part 2 amendment 1 (experiments/PREREG_part2_amendment1.md). Replaces run_prereg2.sh
# after its E6 pass 1. Waits for that chain to exit, then for each run:
#   - retries every cell whose latest error is an infrastructure error (now including the
#     observed DNS failure), up to attempt 3;
#   - sends the declared window fallback once for the 6 e6_briefcase_2085 SNAP_L234/C_L234 cells;
#   - never re-runs any other failed cell. A failed cell that is not an infrastructure error is
#     final; the chain lists it for review and goes on (it no longer stops for it).
# A budget stop still ends the chain.
# Usage: scripts/run_prereg2_amend1.sh <expected-HEAD>
set -uo pipefail
cd "$(dirname "$0")/.."
EXPECTED="${1:?usage: run_prereg2_amend1.sh <expected-HEAD>}"
E6_MISSIONS="e6_apiron_8,e6_apiron_98,e6_briefcase_1785,e6_briefcase_2085,e6_csvkit_1281,e6_csvkit_770,e6_csvkit_800,e6_hashin_110,e6_hashin_131,e6_sqlglot_1177,e6_sqlglot_1819,e6_sqlglot_428"
E8_MISSIONS="mission_02_flip_v2__e8_removed,mission_02_flip_v2__e8_provisional,mission_02_flip_v2__e8_contradict,mission_03_multihop_flip_v2__e8_removed,mission_03_multihop_flip_v2__e8_provisional,mission_03_multihop_flip_v2__e8_contradict,mission_05_sqlglot_flip_v2__e8_removed,mission_05_sqlglot_flip_v2__e8_provisional,mission_05_sqlglot_flip_v2__e8_contradict"
# run_id | missions | arms | budget  (unchanged from run_prereg2.sh)
RUNS=(
  "prereg2-E6|$E6_MISSIONS|A,B0,B1,SNAP_L234,S_L234,S_FULL,C,C_L234,C_NEEDLE|25"
  "prereg2-E4b|mission_01_organic,mission_04_sqlglot_organic|C_NEEDLE|2"
  "prereg2-E8|$E8_MISSIONS|C,SNAP_L234|6"
)
MAX_PASSES=3

head_now=$(git rev-parse HEAD)
[[ "$head_now" == "$EXPECTED"* ]] || { echo "ABORT: HEAD $head_now is not $EXPECTED"; exit 1; }
git ls-files --error-unmatch experiments/PREREG_part2_amendment1.md >/dev/null 2>&1 \
  || { echo "ABORT: amendment not committed"; exit 1; }
git diff --quiet HEAD -- src prompts experiments/PREREG_part2_amendment1.md \
  || { echo "ABORT: src/, prompts/ or the amendment differ from HEAD"; exit 1; }

echo "=== amend1 waiting for run_prereg2.sh to exit $(date -u +%FT%TZ)"
waited=0
while pgrep -f "scripts/run_prereg2.sh" >/dev/null; do
  (( waited >= 16 * 3600 )) && { echo "ABORT: run_prereg2.sh still running after 16h"; exit 1; }
  sleep 60; waited=$((waited + 60))
done
echo "=== amend1 start $(date -u +%FT%TZ) harness=$head_now"

# Prints one of: "RUN <missions_csv> <arms_csv>" lines (cells to run now), then "REVIEW ..." lines,
# then a final "STATE done|run|stop: ...".
plan() {
  uv run python - "$1" "$2" "$3" "$4" <<'PY'
import json, re, sys
from collections import defaultdict
from pathlib import Path
run_id, missions, arms, repeat = sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(","), int(sys.argv[4])
INFRA = re.compile(
    r"JSONDecodeError: Expecting value: line 1 column 1 \(char 0\)|Timeout|timed out|"
    r"ConnectError|RemoteProtocolError|ReadError|WriteError|PoolTimeout|"
    r"HTTP(Status)?Error.*\b(408|409|429|5\d\d)\b|\b(500|502|503|504|529)\b|Connection (reset|aborted|refused)|"
    # Amendment 1: the DNS failure observed in prereg2-E6, verbatim.
    r"Transport error: \[Errno 8\] nodename nor servname provided, or not known"
)
WINDOW = "exceeds the token limit"
# Amendment 1: the declared window fallback (one re-send each).
FALLBACK = {("e6_briefcase_2085", a, r) for a in ("SNAP_L234", "C_L234") for r in (1, 2, 3)}
d = Path("data/raw/eval_checkpoints") / run_id
need, final, review, stop = defaultdict(set), defaultdict(set), [], []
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
            elif INFRA.search(err):
                if n < 3:
                    need[(m, a)].add(r)
                else:
                    final[(m, a)].add(r); review.append(f"{cell} infrastructure error on attempt 3 (final): {err[:160]}")
            elif (m, a, r) in FALLBACK and WINDOW in err and n == 1:
                need[(m, a)].add(r)
            else:
                final[(m, a)].add(r); review.append(f"{cell} final, not retried: {err[:160]}")
groups = defaultdict(list)
for m in missions:
    run_arms = []
    for a in arms:
        if not need.get((m, a)):
            continue
        if final.get((m, a)):  # the harness would re-run the final cell too: skip, list for review
            review.append(f"{m}__{a}: cells {sorted(need[(m, a)])} need a run but r{sorted(final[(m, a)])} is final; not run")
            continue
        run_arms.append(a)
    if run_arms:
        groups[",".join(run_arms)].append(m)
for a, ms in groups.items():
    print("RUN", ",".join(ms), a)
for line in review:
    print("REVIEW", line)
print("STATE " + ("stop: " + " | ".join(stop) if stop else ("run" if groups else "done")))
PY
}

for spec in "${RUNS[@]}"; do
  IFS='|' read -r run_id missions arms budget <<<"$spec"
  for pass in $(seq 1 "$MAX_PASSES"); do
    out=$(plan "$run_id" "$missions" "$arms" 3)
    echo "=== $run_id amend1 plan $pass $(date -u +%FT%TZ)"; echo "$out"
    state=$(echo "$out" | grep '^STATE ' | cut -c7-)
    [[ "$state" == stop:* ]] && { echo "CHAIN STOPPED"; exit 1; }
    [[ "$state" == done ]] && break
    while read -r _ ms as; do
      doppler run -- uv run remand eval --run-id "$run_id" --mission "$ms" --arms "$as" \
        --repeat 3 --budget-usd "$budget"
    done < <(echo "$out" | grep '^RUN ')
  done
  out=$(plan "$run_id" "$missions" "$arms" 3)
  echo "=== $run_id amend1 final"; echo "$out"
  [[ "$(echo "$out" | grep '^STATE ')" == "STATE stop:"* ]] && { echo "CHAIN STOPPED"; exit 1; }
done
echo "CHAIN DONE $(date -u +%FT%TZ)"
