#!/usr/bin/env bash
# Demo controls. Usage: call_now.sh people | call_now.sh <personId> <dadi|bed|helper|grap|helper_count|family> | call_now.sh dry-run on|off
source "$(dirname "$0")/_stack.sh"
API=$(out ApiUrl); HEAD=$(mktemp); trap 'rm -f "$HEAD"' EXIT
printf 'x-admin-token: %s\n' "$(aws ssm get-parameter --name /sardi/admin_token --with-decryption --query Parameter.Value --output text)" >"$HEAD"
post() { curl -fsS -H @"$HEAD" -H 'content-type: application/json' -d "$2" "$API$1"; echo; }
case "${1:-}" in
  people) curl -fsS -H @"$HEAD" "$API/admin/people"; echo;;
  dry-run) [ "$2" = on ] && post /admin/dry-run '{"on":true}' || { [ "$2" = off ] && post /admin/dry-run '{"on":false}'; };;
  "") sed -n 2p "$0";;
  *) post /admin/call-now "{\"personId\":\"$1\",\"callType\":\"$2\"}";;
esac
