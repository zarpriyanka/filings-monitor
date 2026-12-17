#!/usr/bin/env bash
# Deletes everything deploy.sh created on AWS. The Neon database is not touched.
source "$(dirname "$0")/common.sh"

echo "This permanently deletes the Lambdas, schedules, secrets and saved pages in account $ACCOUNT."
read -r -p "Type delete to continue: " answer
[ "$answer" = "delete" ] || fail "Stopped. Nothing was deleted."

# A bucket must be empty before it can be deleted
if aws s3api head-bucket --bucket "$RAW_BUCKET" > /dev/null 2>&1; then
  aws s3 rm "s3://$RAW_BUCKET" --recursive --only-show-errors
fi
aws cloudformation delete-stack --stack-name "$STACK"
aws cloudformation wait stack-delete-complete --stack-name "$STACK"
if aws s3api head-bucket --bucket "$CODE_BUCKET" > /dev/null 2>&1; then
  aws s3 rb "s3://$CODE_BUCKET" --force > /dev/null
fi
aws ssm delete-parameters --names /filings-monitor/database-url /filings-monitor/gemini-api-key > /dev/null
echo "Done. Everything on AWS is deleted."
