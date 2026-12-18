#!/usr/bin/env bash
# Phase 1 and 2 check: runs every reader once on live data and prints one real row per table.
source "$(dirname "$0")/_stack.sh"
NONE="{}"
run() { echo "== $1"; aws lambda invoke --function-name "$STACK-$1" --cli-binary-format raw-in-base64-out --cli-read-timeout 900 \
  --payload "${2:-$NONE}" /tmp/sardi.json --query FunctionError --output text; cat /tmp/sardi.json; echo; }
run reader-weather; run reader-air; run reader-grap-stage
run reader-shelters '{"mode":"full"}'
echo "Shelter positions: one page a second, about 8 minutes the first time."
run reader-shelters '{"mode":"details"}'
run grap-forecast
python3 scripts/show_rows.py "$STACK"
