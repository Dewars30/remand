#!/usr/bin/env bash
# PREREG part 4 (experiments/PREREG_part4.md): run prereg4-rep, C and B1 at n=2, S_FULL at n=<sfull-n>,
# on the missions listed in experiments/prereg4_missions.txt. Part-2 retry policy plus the DNS string:
# only infrastructure errors are retried, up to attempt 3; every other failure is final and listed
# for review (the chain goes on). A budget stop or a non-error, non-ok status ends the chain.
# Usage: scripts/run_prereg4.sh <expected-HEAD> <sfull-n: 1|2>
set -uo pipefail
cd "$(dirname "$0")/.."
EXPECTED="${1:?usage: run_prereg4.sh <expected-HEAD> <sfull-n>}"
SFULL_N="${2:?usage: run_prereg4.sh <expected-HEAD> <sfull-n>}"
RUN_ID=prereg4-rep
BUDGET=10
MAX_PASSES=3
[[ "$SFULL_N" == 1 || "$SFULL_N" == 2 ]] || { echo "ABORT: sfull-n must be 1 or 2"; exit 1; }

head_now=$(git rev-parse HEAD)
[[ "$head_now" == "$EXPECTED"* ]] || { echo "ABORT: HEAD $head_now is not $EXPECTED"; exit 1; }
for f in experiments/PREREG_part4.md experiments/prereg4_missions.txt; do
  git ls-files --error-unmatch "$f" >/dev/null 2>&1 || { echo "ABORT: $f not committed"; exit 1; }
done
git diff --quiet HEAD -- src prompts experiments/PREREG_part4.md experiments/prereg4_missions.txt \
  || { echo "ABORT: src/, prompts/ or the part-4 files differ from HEAD"; exit 1; }
grep -q '^DRAFT' experiments/PREREG_part4.md && { echo "ABORT: PREREG_part4.md is still a draft"; exit 1; }
grep -q "S_FULL n = $SFULL_N" experiments/PREREG_part4.md \
  || { echo "ABORT: PREREG_part4.md does not record S_FULL n = $SFULL_N"; exit 1; }
MISSIONS=$(grep -v '^\s*#' experiments/prereg4_missions.txt | grep . | paste -sd, -)
[[ -n "$MISSIONS" ]] || { echo "ABORT: no missions"; exit 1; }
echo "=== $RUN_ID start $(date -u +%FT%TZ) harness=$head_now sfull_n=$SFULL_N missions=$MISSIONS"

# Prints "RUN <missions_csv> <arms_csv> <repeat>" lines, "REVIEW ..." lines, then "STATE done|run|stop: ...".
plan() {
  uv run python - "$RUN_ID" "$MISSIONS" "$SFULL_N" <<'PY'
import json, re, sys
from collections import defaultdict
from pathlib import Path
run_id, missions, sfull_n = sys.argv[1], sys.argv[2].split(","), int(sys.argv[3])
REPEAT = {"C": 2, "B1": 2, "S_FULL": sfull_n}
INFRA = re.compile(
    r"JSONDecodeError: Expecting value: line 1 column 1 \(char 0\)|Timeout|timed out|"
    r"ConnectError|RemoteProtocolError|ReadError|WriteError|PoolTimeout|"
    r"HTTP(Status)?Error.*\b(408|409|429|5\d\d)\b|\b(500|502|503|504|529)\b|Connection (reset|aborted|refused)|"
    r"Transport error: \[Errno 8\] nodename nor servname provided, or not known"
)
d = Path("data/raw/eval_checkpoints") / run_id
need, final, review, stop = defaultdict(set), defaultdict(set), [], []
for m in missions:
    for a, rep in REPEAT.items():
        for r in range(1, rep + 1):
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
            elif INFRA.search(err) and n < 3:
                need[(m, a)].add(r)
            else:
                final[(m, a)].add(r); review.append(f"{cell} final, not retried: {err[:160]}")
groups = defaultdict(list)
for m in missions:
    for rep in sorted(set(REPEAT.values())):
        run_arms = []
        for a in REPEAT:
            if REPEAT[a] != rep or not need.get((m, a)):
                continue
            if final.get((m, a)):  # the harness would re-run the final cell too
                review.append(f"{m}__{a}: cells {sorted(need[(m, a)])} need a run but r{sorted(final[(m, a)])} is final; not run")
                continue
            run_arms.append(a)
        if run_arms:
            groups[(",".join(run_arms), rep)].append(m)
for (a, rep), ms in groups.items():
    print("RUN", ",".join(ms), a, rep)
for line in review:
    print("REVIEW", line)
print("STATE " + ("stop: " + " | ".join(stop) if stop else ("run" if groups else "done")))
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
