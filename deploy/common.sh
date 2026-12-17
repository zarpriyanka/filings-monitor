#!/usr/bin/env bash
# Shared by the scripts in this folder. Not meant to be run on its own.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

export AWS_PROFILE="${AWS_PROFILE:-filings}"
export AWS_REGION="${AWS_REGION:-us-west-2}"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""
STACK=filings-monitor

fail() { echo "ERROR: $*" >&2; exit 1; }

# Read one value from .env without running the file as code
from_env() { grep "^$1=" .env | tail -1 | cut -d= -f2- | tr -d '\r' || true; }

WHO=$(aws sts get-caller-identity --query Arn --output text) \
  || fail "Not signed in to AWS. Run: aws login --profile $AWS_PROFILE"
[[ "$WHO" != *:root ]] || fail "You're signed in as root. Sign in as your IAM user instead."
ACCOUNT=$(echo "$WHO" | cut -d: -f5)
CODE_BUCKET="filings-monitor-code-$ACCOUNT-$AWS_REGION"
RAW_BUCKET="filings-monitor-raw-$ACCOUNT-$AWS_REGION"
