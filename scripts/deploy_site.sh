#!/usr/bin/env bash
# Builds the site against the deployed API and publishes it on Amplify Hosting.
source "$(dirname "$0")/_stack.sh"
APP=$(out SiteAppId)
export VITE_API_URL=$(out ApiUrl) VITE_REGION=$AWS_REGION VITE_MAP_KEY=$(aws location describe-key --key-name "$(out MapKeyName)" --query Key --output text)
(cd site && npm ci --no-fund --no-audit && npm run build)
python3 -c 'import shutil; shutil.make_archive("site-dist","zip","site/dist")'
read -r JOB URL < <(aws amplify create-deployment --app-id "$APP" --branch-name main --query '[jobId,zipUploadUrl]' --output text)
curl -fsS -T site-dist.zip "$URL"
aws amplify start-deployment --app-id "$APP" --branch-name main --job-id "$JOB" --query jobSummary.status --output text
echo "Live in about a minute: $(out SiteUrl)"
