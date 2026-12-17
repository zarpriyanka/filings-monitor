#!/usr/bin/env bash
# Runs the pipeline now instead of waiting for the daily schedule.
source "$(dirname "$0")/common.sh"
mkdir -p build

invoke() {
  echo "Running the $1..."
  # No read timeout: the analyzer pauses between releases. One attempt: never run it twice.
  error=$(AWS_MAX_ATTEMPTS=1 aws lambda invoke --function-name "filings-monitor-$1" \
    --cli-read-timeout 0 --query FunctionError --output text build/result.json)
  cat build/result.json; echo
  [ "$error" = "None" ] || fail "The $1 failed. See: aws logs tail /aws/lambda/filings-monitor-$1 --profile $AWS_PROFILE --region $AWS_REGION"
}

invoke scraper
echo "Giving the processor 30 seconds to handle the new files..."
sleep 30
invoke analyzer
echo
echo "Processor log, last 10 minutes:"
aws logs tail /aws/lambda/filings-monitor-processor --since 10m --format short | grep -E "Processed|ERROR|Error" || echo "(nothing new)"
