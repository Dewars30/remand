#!/usr/bin/env bash
# PREREG part 5 (E10): when HTTP 429s exceed 10% of prereg5-e10's calls (after at least 20 calls),
# pause its eval processes (SIGSTOP) for 15 minutes, then resume them (SIGCONT). Every pause is logged.
cd "$(dirname "$0")/.."
LOG=data/raw/runs/prereg5.log; OUT=data/raw/runs/prereg5_watch.log
seen429=0
while true; do
  if grep -q "CHAIN DONE\|CHAIN STOPPED" "$LOG" 2>/dev/null; then echo "$(date -u +%FT%TZ) chain ended; watcher exits" >>"$OUT"; exit 0; fi
  [[ -f data/raw/runs/BREAKER_prereg5.tripped ]] && { echo "$(date -u +%FT%TZ) breaker tripped; watcher exits" >>"$OUT"; exit 0; }
  calls=$(grep -o "calls=[0-9]*" "$LOG" 2>/dev/null | tail -1 | cut -d= -f2); calls=${calls:-0}
  n429=$(grep -c "HTTP 429" "$LOG" 2>/dev/null); n429=${n429:-0}
  if [[ $calls -ge 20 && $((n429 * 10)) -gt $calls && $n429 -gt $seen429 ]]; then
    pids=$(pgrep -f "run-id prereg5-e10")
    if [[ -n "$pids" ]]; then
      kill -STOP $pids; echo "$(date -u +%FT%TZ) PAUSE: 429s=$n429 calls=$calls pids=${pids//$'\n'/ }" >>"$OUT"
      sleep 900
      kill -CONT $pids; echo "$(date -u +%FT%TZ) RESUME after 15 min: pids=${pids//$'\n'/ }" >>"$OUT"
    fi
    seen429=$n429
  fi
  sleep 60
done
