#!/usr/bin/env bash
# Truth-bound motion guard. Fails when site code under web/src/components or
# web/src/game, web/src/lib, ExpertApp.tsx or Root.tsx contains motion that is not tied to a recorded event or a user action:
#   Math.random, setInterval, Infinity (e.g. `repeat: Infinity` in motion props),
#   Math.sin/Math.cos driven by now/time, and infinite CSS utility animations.
# A line may opt out only with a trailing `// motion-ok: <reason>` comment.
# web/src/lib/sound.ts is audio and is not scanned.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

TARGETS=(web/src/components web/src/game web/src/ExpertApp.tsx web/src/Root.tsx web/src/lib)
PATTERN='Math\.random|setInterval|\bInfinity\b|Math\.(sin|cos)\([^)]*([Nn]ow|[Tt]ime)|animate-(spin|pulse|ping|bounce)|animation-iteration-count:[[:space:]]*infinite'

hits="$(grep -rnE --include='*.ts' --include='*.tsx' --include='*.css' --exclude=sound.ts "$PATTERN" "${TARGETS[@]}" || true)"
bad="$(printf '%s\n' "$hits" | grep -vE '//[[:space:]]*motion-ok:[[:space:]]*[^[:space:]]' | grep -v '^$' || true)"
ok="$(grep -rnE --include='*.ts' --include='*.tsx' '//[[:space:]]*motion-ok:' "${TARGETS[@]}" || true)"

if [[ -n "$ok" ]]; then
  echo "motion-ok exemptions:"
  printf '%s\n' "$ok" | sed 's/^/  /'
fi

if [[ -n "$bad" ]]; then
  echo "Untruthful motion found (tie it to a recorded event or a user action, or add '// motion-ok: <reason>'):" >&2
  printf '%s\n' "$bad" | sed 's/^/  /' >&2
  exit 1
fi
echo "truthful-motion guard: clean"
