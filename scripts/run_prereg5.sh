#!/usr/bin/env bash
# PREREG part 5 (experiments/PREREG_part5.md): run prereg5-e10:
#   1) S_FULL and B1 at n=3 (primary head-to-head, interleaved by mission)
#   2) A at n=3 (handoff-only floor)
#   3) C at n=<c-n> (0, 1, or 2 per deadline rule)
# Part-4 infra-only retry policy: only infrastructure errors are retried up to attempt 3;
# every other failure is final and never retried. Budget cap $20 at list price.
# Usage: scripts/run_prereg5.sh <expected-HEAD> <c-n: 0|1|2>
set -uo pipefail
cd "$(dirname "$0")/.."
EXPECTED="${1:?usage: run_prereg5.sh <expected-HEAD> <c-n: 0|1|2>}"
C_N="${2:?usage: run_prereg5.sh <expected-HEAD> <c-n: 0|1|2>}"
RUN_ID=prereg5-e10
BUDGET=20
MAX_PASSES=3
[[ "$C_N" == 0 || "$C_N" == 1 || "$C_N" == 2 ]] || { echo "ABORT: c-n must be 0, 1, or 2"; exit 1; }

head_now=$(git rev-parse HEAD)
[[ "$head_now" == "$EXPECTED"* ]] || { echo "ABORT: HEAD $head_now is not $EXPECTED"; exit 1; }
for f in experiments/PREREG_part5.md experiments/prereg5_missions.txt experiments/e10_records.json experiments/e10_blind_check.md; do
  git ls-files --error-unmatch "$f" >/dev/null 2>&1 || { echo "ABORT: $f not committed"; exit 1; }
done
git diff --quiet HEAD -- src prompts experiments/PREREG_part5.md experiments/prereg5_missions.txt experiments/e10_records.json experiments/e10_blind_check.md \
  || { echo "ABORT: src/, prompts/, or the part-5 files differ from HEAD"; exit 1; }
grep -q '^DRAFT' experiments/PREREG_part5.md && { echo "ABORT: PREREG_part5.md is still a draft"; exit 1; }
if [[ "$C_N" == 0 ]]; then
  grep -q "Decision at launch: C not run" experiments/PREREG_part5.md \
    || { echo "ABORT: PREREG_part5.md does not record 'Decision at launch: C not run'"; exit 1; }
else
  grep -q "Decision at launch: C n = $C_N" experiments/PREREG_part5.md \
    || { echo "ABORT: PREREG_part5.md does not record 'Decision at launch: C n = $C_N'"; exit 1; }
fi

MISSIONS=$(grep -v '^\s*#' experiments/prereg5_missions.txt | grep . | paste -sd, -)
[[ -n "$MISSIONS" ]] || { echo "ABORT: no missions"; exit 1; }
echo "=== $RUN_ID start $(date -u +%FT%TZ) harness=$head_now c_n=$C_N missions=$MISSIONS"

# Prints ordered "RUN <missions_csv> <arms_csv> <repeat>" lines (S_FULL,B1 first; then A; then C),
# "REVIEW ..." lines, then "STATE done|run|stop: ...".
plan() {
  uv run python - "$RUN_ID" "$MISSIONS" "$C_N" <<'PY'
import json, re, sys
from collections import defaultdict
from pathlib import Path

run_id, missions, c_n = sys.argv[1], sys.argv[2].split(","), int(sys.argv[3])
STAGES: list[tuple[list[str], int]] = [
    (["S_FULL", "B1"], 3),
    (["A"], 3),
]
if c_n > 0:
    STAGES.append((["C"], c_n))

INFRA = re.compile(
    r"JSONDecodeError: Expecting value: line 1 column 1 \(char 0\)|Timeout|timed out|"
    r"ConnectError|RemoteProtocolError|ReadError|WriteError|PoolTimeout|"
    r"HTTP(Status)?Error.*\b(408|409|429|5\d\d)\b|\b(500|502|503|504|529)\b|Connection (reset|aborted|refused)|"
    r"Transport error: \[Errno 8\] nodename nor servname provided, or not known"
)

d = Path("data/raw/eval_checkpoints") / run_id
need, final, review, stop = defaultdict(set), defaultdict(set), [], []
for arms, rep in STAGES:
    for m in missions:
        for a in arms:
            for r in range(1, rep + 1):
                if (d / f"{m}__{a}__r{r}.json").exists():
                    continue
                atts = sorted(
                    (d / "attempts").glob(f"{m}__{a}__r{r}__a*.json"),
                    key=lambda p: int(p.stem.rsplit("__a", 1)[1]),
                )
                if not atts:
                    need[(m, a)].add(r)
                    continue
                meta = json.loads(atts[-1].read_text())["meta"]
                err, n = meta.get("error") or "", meta["attempt"]
                cell = f"{m}__{a}__r{r} a{n}"
                if meta["status"] != "error":
                    stop.append(f"{cell} status={meta['status']}")
                elif INFRA.search(err) and n < 3:
                    need[(m, a)].add(r)
                else:
                    final[(m, a)].add(r)
                    review.append(f"{cell} final, not retried: {err[:160]}")

runs: list[tuple[list[str], list[str], int]] = []
for arms, rep in STAGES:
    stage_groups: dict[str, list[str]] = defaultdict(list)
    for m in missions:
        run_arms = []
        for a in arms:
            if not need.get((m, a)):
                continue
            if final.get((m, a)):
                review.append(
                    f"{m}__{a}: cells {sorted(need[(m, a)])} need a run but r{sorted(final[(m, a)])} is final; not run"
                )
                continue
            run_arms.append(a)
        if run_arms:
            stage_groups[",".join(run_arms)].append(m)
    for arm_csv, ms in stage_groups.items():
        runs.append((ms, arm_csv.split(","), rep))

for ms, arm_list, rep in runs:
    print("RUN", ",".join(ms), ",".join(arm_list), rep)
for line in review:
    print("REVIEW", line)
print("STATE " + ("stop: " + " | ".join(stop) if stop else ("run" if runs else "done")))
PY
}

for pass in $(seq 1 "$MAX_PASSES"); do
  out=$(plan)
  echo "=== $RUN_ID plan $pass $(date -u +%FT%TZ)"; echo "$out"
  state=$(echo "$out" | grep '^STATE ' | cut -c7-)
  [[ "$state" == stop:* ]] && { echo "CHAIN STOPPED"; exit 1; }
  [[ "$state" == done ]] && break
  while read -r _ ms as rep; do
    doppler run -- uv run remand eval --run-id "$RUN_ID" --mission "$ms" --arms "$as" \
      --repeat "$rep" --budget-usd "$BUDGET"
  done < <(echo "$out" | grep '^RUN ')
done
out=$(plan)
echo "=== $RUN_ID final"; echo "$out"
[[ "$(echo "$out" | grep '^STATE ')" == "STATE stop:"* ]] && { echo "CHAIN STOPPED"; exit 1; }
echo "CHAIN DONE $(date -u +%FT%TZ)"
