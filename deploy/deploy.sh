#!/usr/bin/env bash
# Creates the AWS resources, or updates them if they already exist.
source "$(dirname "$0")/common.sh"

[ -f .env ] || fail "No .env file found"
EMAIL=$(from_env CONTACT_EMAIL)
DB_URL=$(from_env NEON_DATABASE_URL)
GEMINI_KEY=$(from_env GEMINI_API_KEY)
MODEL=$(from_env GEMINI_MODEL)
[[ "$EMAIL" == *@* ]] || fail "Set CONTACT_EMAIL in .env"
[[ "$DB_URL" == postgresql://* ]] || fail "Set NEON_DATABASE_URL in .env (no quotes)"
[ -n "$GEMINI_KEY" ] || fail "Set GEMINI_API_KEY in .env"

echo "1/4 Packaging the code"
rm -rf build && mkdir -p build/lambda
# Download the Linux versions of the libraries, because Lambda doesn't run macOS
docker run --rm -v "$PWD:/app" -w /app python:3.13-slim \
  pip install --quiet --disable-pip-version-check --root-user-action=ignore --no-compile \
  --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 --only-binary=:all: \
  --target build/lambda -r requirements/lambda.txt
cp -R shared scraper processor analyzer build/lambda/
find build/lambda -name __pycache__ -type d -prune -exec rm -rf {} +

echo "2/4 Saving secrets, encrypted, in Parameter Store"
SECRET_FILE=$(mktemp)
trap 'rm -f "$SECRET_FILE"' EXIT
put_secret() { # via a private temp file, so the value never shows in the process list
  printf '%s' "$2" > "$SECRET_FILE"
  aws ssm put-parameter --name "$1" --type SecureString --overwrite \
    --value "file://$SECRET_FILE" > /dev/null
}
put_secret /filings-monitor/database-url "$DB_URL"
put_secret /filings-monitor/gemini-api-key "$GEMINI_KEY"

echo "3/4 Uploading the code"
aws s3api head-bucket --bucket "$CODE_BUCKET" > /dev/null 2>&1 || aws s3 mb "s3://$CODE_BUCKET"
aws cloudformation package --template-file deploy/template.yaml \
  --s3-bucket "$CODE_BUCKET" --output-template-file build/packaged.yaml > /dev/null

echo "4/4 Creating the AWS resources (a few minutes the first time)"
aws cloudformation deploy --stack-name "$STACK" --template-file build/packaged.yaml \
  --capabilities CAPABILITY_IAM CAPABILITY_AUTO_EXPAND --no-fail-on-empty-changeset \
  --parameter-overrides "ContactEmail=$EMAIL" "GeminiModel=${MODEL:-gemini-3.1-flash-lite}"

echo "Done. Try it with: ./deploy/run.sh"
