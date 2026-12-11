#!/usr/bin/env bash
# PREREG part 3: pause E9 (SIGSTOP) when HTTP 429s exceed 10% of its calls; resume after prereg2-E6 finishes.
cd "$(dirname "$0")/.."
LOG9=data/raw/runs/prereg3.log; LOG2=data/raw/runs/prereg2.log; OUT=data/raw/runs/prereg3_watch.log
paused=0
while true; do
  pids=$(pgrep -f "run-id prereg3-E9")
  if grep -q "CHAIN DONE\|CHAIN STOPPED" "$LOG9" 2>/dev/null; then echo "$(date -u +%FT%TZ) E9 chain ended; watcher exits" >>"$OUT"; exit 0; fi
  calls=$(grep -o "calls=[0-9]*" "$LOG9" 2>/dev/null | tail -1 | cut -d= -f2); calls=${calls:-0}
  n429=$(grep -c "HTTP 429" "$LOG9" 2>/dev/null); n429=${n429:-0}
  e6done=$(grep -c "prereg2-E6 after pass .*: done\|prereg2-E4b pass 1\|CHAIN DONE\|CHAIN STOPPED" "$LOG2")
  if [[ $paused == 0 && $calls -ge 20 && $((n429 * 10)) -gt $calls && $e6done == 0 ]]; then
    [[ -n "$pids" ]] && kill -STOP $pids; paused=1
    echo "$(date -u +%FT%TZ) PAUSE E9: 429s=$n429 calls=$calls pids=$pids" >>"$OUT"
  elif [[ $paused == 1 && $e6done -gt 0 ]]; then
    [[ -n "$pids" ]] && kill -CONT $pids; paused=0
    echo "$(date -u +%FT%TZ) RESUME E9 after prereg2-E6 finished: pids=$pids" >>"$OUT"
  fi
  sleep 60
done
