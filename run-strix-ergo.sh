#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/scripts/bedrock-ergo-env.sh"
cd "$(dirname "$0")/strix-src"
export LLM_PREFLIGHT_TIMEOUT=180 LLM_TIMEOUT=240 STRIX_TELEMETRY=false
exec timeout --signal=TERM --kill-after=30s 900s .venv/bin/strix \
  -n -t ../strix-fixture --scan-mode quick --scope-mode full \
  --max-budget 2 --max-turns 12 --instruction-file ../strix-instructions.txt "$@"
