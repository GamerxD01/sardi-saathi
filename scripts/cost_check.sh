#!/usr/bin/env bash
# This month's cost before and after credits. Cost Explorer itself charges $0.01 per request, so don't loop this.
source "$(dirname "$0")/_stack.sh"
START=$(date -u +%Y-%m-01); END=$(date -u -d tomorrow +%Y-%m-%d)
aws ce get-cost-and-usage --region us-east-1 --time-period "Start=$START,End=$END" --granularity MONTHLY --metrics UnblendedCost \
  --group-by Type=DIMENSION,Key=RECORD_TYPE --query 'ResultsByTime[].Groups[].[Keys[0],Metrics.UnblendedCost.Amount]' --output table
aws cloudformation list-stack-resources --stack-name "$STACK" --query 'StackResourceSummaries[].[ResourceType,PhysicalResourceId]' --output table
