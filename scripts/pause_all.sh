#!/usr/bin/env bash
source "$(dirname "$0")/_stack.sh"
python3 scripts/schedules.py pause "$STACK"
