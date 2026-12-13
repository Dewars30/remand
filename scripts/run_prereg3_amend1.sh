#!/usr/bin/env bash
# PREREG part 3, amendment 1 (experiments/PREREG_part3_amendment1.md): attempt 2 of SNAP_L234 on
# the 8 over-window E9 bundles, under run id prereg3-E9. Runs beside the main E9 chain.
# A mission is re-run only after both its attempt-1 errors are on disk (no attempt-number race).
# Infrastructure errors are retried up to attempt 3; any other error is reported, not retried.
# Window fallback: an uncut SNAP_L234 cell on an under-window bundle whose attempt fails with
# HTTP 400 "exceeds the token limit" is re-sent once (the harness fits it to the margin budget).
# Every attempt>=2 Snap call's snap_input_tokens is logged against the 393,216 limit.
# Usage: scripts/run_prereg3_amend1.sh <expected-HEAD> over|under
#   over:  attempt 2 of the 16 over-window cells (needs the Snap-token budget, 3aab94b).
#   under: window fallback on the 5 under-window bundles (needs the harness worktree's fallback code merged).
set -uo pipefail
cd "$(dirname "$0")/.."
EXPECTED="${1:?usage: run_prereg3_amend1.sh <expected-HEAD> over|under}"
PHASE="${2:?usage: run_prereg3_amend1.sh <expected-HEAD> over|under}"
RUN=prereg3-E9
DIR="data/raw/eval_checkpoints/$RUN"
TOKLOG="data/raw/runs/prereg3_amend1_tokens.tsv"
OVER=(mission_01_organic_l2v2 e6_briefcase_1785_l2v2 e6_briefcase_2085_l2v2 e6_csvkit_1281_l2v2
      e6_csvkit_770_l2v2 e6_csvkit_800_l2v2 e6_sqlglot_1177_l2v2 e6_sqlglot_1819_l2v2)
UNDER=(e6_apiron_8_l2v2 e6_apiron_98_l2v2 e6_hashin_110_l2v2 e6_hashin_131_l2v2 e6_sqlglot_428_l2v2)
WAIT_LIMIT=$((14 * 3600))   # hard timeout per mission while waiting for the main pass

head_now=$(git rev-parse HEAD)
[[ "$head_now" == "$EXPECTED"* ]] || { echo "ABORT: HEAD $head_now is not $EXPECTED"; exit 1; }
git ls-files --error-unmatch experiments/PREREG_part3_amendment1.md >/dev/null 2>&1 \
  || { echo "ABORT: amendment not committed"; exit 1; }
git diff --quiet HEAD -- src prompts experiments/PREREG_part3_amendment1.md \
  || { echo "ABORT: src/, prompts/ or the amendment differ from HEAD"; exit 1; }

# cell state: ok | err_infra | err_window | err_other | none  (latest attempt)
cell_state() {
  uv run python - "$DIR" "$1" "$2" <<'PY'
import json, re, sys
from pathlib import Path
d, m, r = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
INFRA = re.compile(
    r"JSONDecodeError: Expecting value: line 1 column 1 \(char 0\)|Timeout|timed out|"
    r"ConnectError|RemoteProtocolError|ReadError|WriteError|PoolTimeout|"
    r"HTTP(Status)?Error.*\b(408|409|429|5\d\d)\b|\b(500|502|503|504|529)\b|Connection (reset|aborted|refused)"
)
if (d / f"{m}__SNAP_L234__r{r}.json").exists():
    print("ok 0"); sys.exit()
atts = sorted((d / "attempts").glob(f"{m}__SNAP_L234__r{r}__a*.json"),
              key=lambda p: int(p.stem.rsplit("__a", 1)[1]))
if not atts:
    print("none 0"); sys.exit()
meta = json.loads(atts[-1].read_text())["meta"]
err = meta["error"] or ""
if meta["status"] == "error" and "exceeds the token limit" in err:
    kind = "err_window"
elif meta["status"] == "error" and INFRA.search(err):
    kind = "err_infra"
else:
    kind = "err_other"
print(kind, meta["attempt"])
PY
}

log_tokens() {
  uv run python - "$DIR" "$1" "$TOKLOG" <<'PY'
import json, sys
from pathlib import Path
d, m, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
seen = set(out.read_text().splitlines()) if out.exists() else set()
if not out.exists():
    out.write_text("ts\tmission\trepeat\tattempt\tstatus\tsnap_input_tokens\tlimit\tmargin\tstate_tokens_sent_o200k\tl2_tokens_cut\n")
for line in (d / "ledger.jsonl").read_text().splitlines():
    r = json.loads(line)
    if r.get("arm") != "SNAP_L234" or r.get("mission_id") != m or r.get("attempt", 1) < 2:
        continue
    tok = r.get("snap_input_tokens")
    cut = {}
    ck = d / f"{m}__SNAP_L234__r{r['repeat']}.json"
    if ck.exists():
        res = json.loads(ck.read_text()).get("result", {})
        cut = (res.get("snap_triage") or {}).get("window_cut") or {}
    row = "\t".join(str(x) for x in (
        r.get("ts"), m, r["repeat"], r["attempt"], r.get("status"), tok, 393216,
        (393216 - tok) if tok else "", cut.get("state_tokens_sent", ""), cut.get("l2_tokens_cut", "")))
    if row not in seen:
        with out.open("a") as f:
            f.write(row + "\n")
        print("TOKENS", row)
PY
}

git merge-base --is-ancestor 3aab94b HEAD || { echo "ABORT: Snap-token budget 3aab94b not in HEAD"; exit 1; }
if [[ "$PHASE" == under ]]; then
  grep -rq "window_fallback" src/remand/eval/ || { echo "ABORT: window fallback code not merged"; exit 1; }
  OVER=()
elif [[ "$PHASE" == over ]]; then
  UNDER=()
else
  echo "ABORT: phase must be over or under"; exit 1
fi
echo "=== amend1 $PHASE start $(date -u +%FT%TZ) harness=$head_now"
for m in "${OVER[@]+"${OVER[@]}"}"; do
  waited=0
  until read -r s1 a1 < <(cell_state "$m" 1) && read -r s2 a2 < <(cell_state "$m" 2) \
        && [[ "$s1" != none && "$s2" != none ]]; do
    (( waited >= WAIT_LIMIT )) && { echo "ABORT: timed out waiting for attempt 1 of $m"; exit 1; }
    sleep 60; waited=$((waited + 60))
  done
  for pass in 1 2; do
    read -r s1 a1 < <(cell_state "$m" 1); read -r s2 a2 < <(cell_state "$m" 2)
    echo "--- $m pass $pass: r1=$s1/a$a1 r2=$s2/a$a2"
    run=0
    # The harness re-runs every cell of the mission that lacks an ok result, so an infra retry is
    # skipped when the other repeat ended in a non-infrastructure error (that one is not retried).
    if [[ $pass == 2 && ( ( "$s1" == err_other || "$s1" == err_window ) && "$a1" -ge 2 || ( "$s2" == err_other || "$s2" == err_window ) && "$a2" -ge 2 ) ]]; then
      echo "--- $m: non-infrastructure error on attempt >=2; no retry (report to T)"; continue
    fi
    for pair in "$s1 $a1" "$s2 $a2"; do
      read -r s a <<<"$pair"
      if [[ $pass == 1 && "$s" != ok && "$a" == 1 ]]; then run=1; fi        # attempt 2
      if [[ $pass == 2 && "$s" == err_infra && "$a" -lt 3 && "$a" -ge 2 ]]; then run=1; fi  # infra retry
    done
    (( run )) || continue
    doppler run -- uv run remand eval --run-id "$RUN" --mission "$m" --arms SNAP_L234 \
      --repeat 2 --budget-usd 30
    log_tokens "$m"
  done
done
# Window fallback on the under-window bundles (uncut requests).
for m in "${UNDER[@]+"${UNDER[@]}"}"; do
  waited=0
  until read -r s1 a1 < <(cell_state "$m" 1) && read -r s2 a2 < <(cell_state "$m" 2) \
        && [[ "$s1" != none && "$s2" != none && "$s1" != err_infra && "$s2" != err_infra ]]; do
    # err_infra cells are the main chain's to retry; wait for them to settle.
    (( waited >= WAIT_LIMIT )) && { echo "ABORT: timed out waiting for $m"; exit 1; }
    sleep 60; waited=$((waited + 60))
  done
  [[ "$s1" != err_window && "$s2" != err_window ]] && { echo "--- $m: no window fallback needed (r1=$s1 r2=$s2)"; continue; }
  # Running the mission re-runs every cell without an ok result; refuse if that would re-run a
  # cell that failed some other way, or a cell that already had its fallback.
  if [[ "$s1" == err_other || "$s2" == err_other ]] \
     || [[ "$s1" == err_window && "$a1" -ge 2 ]] || [[ "$s2" == err_window && "$a2" -ge 2 ]] \
     || ls "$DIR"/attempts/"$m"__SNAP_L234__r*__a*.json 2>/dev/null | xargs grep -l '"fallback": true' >/dev/null 2>&1; then
    echo "--- $m: fallback not run (r1=$s1/a$a1 r2=$s2/a$a2); report to T"; continue
  fi
  echo "--- $m WINDOW FALLBACK: r1=$s1/a$a1 r2=$s2/a$a2"
  doppler run -- uv run remand eval --run-id "$RUN" --mission "$m" --arms SNAP_L234 \
    --repeat 2 --budget-usd 30
  log_tokens "$m"
done
echo "=== amend1 final state"
for m in "${OVER[@]+"${OVER[@]}"}" "${UNDER[@]+"${UNDER[@]}"}"; do echo "$m r1=$(cell_state "$m" 1) r2=$(cell_state "$m" 2)"; done
echo "AMEND1 $PHASE DONE $(date -u +%FT%TZ)"
