#!/usr/bin/env bash
# Builds and deploys the backend. Usage: ALERT_EMAIL=you@... [COLD_MARK=8] scripts/deploy.sh
source "$(dirname "$0")/_stack.sh"
: "${ALERT_EMAIL:?Set ALERT_EMAIL to the address that should get failure alerts}"
BUILD=(sam build); command -v python3.12 >/dev/null || BUILD+=(--use-container)
"${BUILD[@]}"
sam deploy --stack-name "$STACK" --resolve-s3 --capabilities CAPABILITY_IAM --no-confirm-changeset --no-fail-on-empty-changeset \
  --parameter-overrides "AlertEmail=$ALERT_EMAIL" "ColdMark=${COLD_MARK:-8}"
echo "API:  $(out ApiUrl)"; echo "Site: $(out SiteUrl)"
