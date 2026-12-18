#!/usr/bin/env bash
# Phase 8 checks. Repo checks always run; live checks run when the stack is deployed.
source "$(dirname "$0")/_stack.sh"
FAIL=0
ok() { echo "PASS  $1"; }; no() { echo "FAIL  $1"; FAIL=1; }
none() { if [ -z "$2" ]; then ok "$1"; else no "$1"; echo "$2" | head -5; fi; }
none "no placeholder words outside the tests" "$(git grep -nIiwE 'lorem|mock|dummy|fake|test@[a-z]+' -- src site/src template.yaml || true)"
none "no Indian phone number in files or history" "$(git log -p --all | grep -nE '\+?91[ -]?[6-9][0-9]{9}([^0-9]|$)' | grep -vE '[0-9a-f]{24}' || true)"
none "no secrets in history" "$(git log -p --all | grep -nE 'AKIA[0-9A-Z]{16}|AC[0-9a-f]{32}|SK[0-9a-f]{32}|BEGIN [A-Z ]*PRIVATE KEY' || true)"
none "only GamerxD01 as author and committer" "$(git log --all --format='%an <%ae>|%cn <%ce>' | sort -u | grep -v '^GamerxD01 <178981914+GamerxD01@users.noreply.github.com>|GamerxD01 <178981914+GamerxD01@users.noreply.github.com>$' || true)"
none "no co-author lines" "$(git log --all --format=%B | grep -iE 'co-authored-by|generated with' || true)"
if python3 -m pytest -q >/tmp/sardi-tests.txt 2>&1; then ok "tests (allowlist, signatures, guardrail fallback, masking)"; else no "tests"; tail -15 /tmp/sardi-tests.txt; fi
if API=$(out ApiUrl 2>/dev/null) && [ -n "$API" ]; then
  for r in twiml gather status; do
    code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$API/$r?callId=x" -d 'CallSid=CA0'); [ "$code" = 403 ] && ok "/$r rejects an unsigned request" || no "/$r answered $code"
  done
  for r in home map scorecard calls; do
    code=$(curl -s -o /dev/null -w '%{http_code}' "$API/api/$r"); [ "$code" = 200 ] && ok "/api/$r" || no "/api/$r answered $code"
  done
  code=$(curl -s -o /dev/null -w '%{http_code}' "$API/admin/people"); [ "$code" = 401 ] && ok "admin needs the token" || no "admin answered $code"
  code=$(curl -s -o /dev/null -w '%{http_code}' "$(out SiteUrl)"); [ "$code" = 200 ] && ok "site is up" || no "site answered $code"
else echo "SKIP  live checks: the stack is not deployed or AWS is not signed in"; fi
exit $FAIL
