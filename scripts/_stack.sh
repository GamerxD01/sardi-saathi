# Shared settings, sourced by the other scripts.
set -euo pipefail
export AWS_REGION=ap-south-1 AWS_DEFAULT_REGION=ap-south-1 AWS_PAGER="" SAM_CLI_TELEMETRY=0
STACK=${STACK:-sardi-saathi}
cd "$(dirname "${BASH_SOURCE[0]}")/.."
out() { aws cloudformation describe-stacks --stack-name "$STACK" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
