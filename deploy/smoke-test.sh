#!/usr/bin/env bash
# Start the production stack file with the given images on an empty database and check it works,
# without touching production. Run by CI before every deploy.
#
#   deploy/smoke-test.sh <image-tag>
#
# Catches images that don't start, migrations that fail on a clean database, stack file mistakes,
# missing security headers and secrets in the access logs.
# It also rehearses a rollback: the api must still start when the database is ahead of it.
set -euo pipefail

export IMAGE_TAG=${1:?usage: smoke-test.sh <image-tag>}
export POSTGRES_PASSWORD=smoke-password
export SESSION_SECRET=smoke-session-secret-at-least-32-characters
export ENCRYPTION_SECRET=smoke-encryption-secret-at-least-32-chars
export GOOGLE_CLIENT_ID=smoke-client-id
export GOOGLE_CLIENT_SECRET=smoke-client-secret
export ALLOWED_EMAILS=smoke@example.com

DIR=$(cd "$(dirname "$0")" && pwd)
BASE=http://127.0.0.1:8094
compose=(docker compose -p expenses-smoke -f "$DIR/compose.edge.yaml" -f "$DIR/compose.smoke.yaml")

finish() {
  local code=$?
  if [ "$code" -ne 0 ]; then
    echo "❌ Smoke test failed. The running version was not touched."
    "${compose[@]}" ps -a || true
    "${compose[@]}" logs --tail 40 api web || true
  fi
  "${compose[@]}" down --remove-orphans >/dev/null 2>&1 || true
  exit "$code"
}
trap finish EXIT

# check <description> <text expected in the output> <curl args...>
check() {
  local description=$1 expected=$2 output
  shift 2
  output=$(curl -s --max-time 10 "$@")
  if ! grep -q -- "$expected" <<<"$output"; then
    echo "   ${description}: expected '${expected}', got: ${output:0:300}"
    return 1
  fi
  echo "   ${description}: ok"
}

echo "🚀 Starting the stack on ${IMAGE_TAG}"
"${compose[@]}" up -d --wait --wait-timeout 180

echo "🩺 Checking it through the web container"
check "health, database and migrations" '"database":"up"' "$BASE/api/health"
check "home page" 'id="root"' "$BASE/"
# Caddy adds a Via header, and nginx doesn't compress requests with one unless told to.
script=$(curl -s --max-time 10 "$BASE/" | grep -oE '/assets/[^"]+\.js' | head -1)
check "script is compressed behind Caddy" 'Content-Encoding: gzip' -D - -o /dev/null \
  -H 'Accept-Encoding: gzip' -H 'Via: 1.1 Caddy' "$BASE$script"
check "a deep link serves the app" 'id="root"' "$BASE/overview"
check "robots.txt is a real file" 'User-agent' "$BASE/robots.txt"
check "privacy policy without JavaScript" 'Google user data we access' "$BASE/privacy"
check "privacy policy has the Limited Use statement" 'Limited Use requirements' "$BASE/privacy"
check "terms without JavaScript" 'The AI makes mistakes' "$BASE/terms"
check "home page describes the app without JavaScript" 'personal expense tracker' "$BASE/"
check "Google sign-in offered, dev login off" '"google":true,"dev_login":false' "$BASE/api/auth/options"
check "Google sign-in redirects" 'location: https://accounts.google.com' -D - -o /dev/null "$BASE/api/auth/google/start"
check "dev login is blocked" '^404' -o /dev/null -w '%{http_code}' -X POST \
  -H 'content-type: application/json' -d '{"email":"smoke@example.com"}' "$BASE/api/auth/dev-login"
check "signed out, the api answers 401" '^401' -o /dev/null -w '%{http_code}' "$BASE/api/me"
check "app shell can't be framed" 'X-Frame-Options: DENY' -D - -o /dev/null "$BASE/overview"
check "app shell sends a referrer policy" 'Referrer-Policy: strict-origin' -D - -o /dev/null "$BASE/"

echo "🔑 Checking the logs keep no sign-in code"
curl -s -o /dev/null --max-time 10 "$BASE/api/auth/google/callback?code=smoke-sign-in-code&state=smoke-state"
sleep 1
for service in api web; do
  logs=$("${compose[@]}" logs "$service" 2>&1)
  if grep -q 'smoke-sign-in-code' <<<"$logs" || ! grep -q 'google/callback?\[hidden\]' <<<"$logs"; then
    echo "   ${service} logged the sign-in code, or not the request: $(grep 'google/callback' <<<"$logs")"
    exit 1
  fi
  echo "   ${service} access log: ok"
done

echo "⏪ Rehearsing a rollback: the database is ahead of this image"
"${compose[@]}" exec -T postgres psql -U expenses -d expenses -qc \
  "UPDATE alembic_version SET version_num = 'from_a_newer_version'"
"${compose[@]}" up -d --force-recreate --wait --wait-timeout 120 api
check "still starts and serves" '"database":"up"' "$BASE/api/health"

echo "✅ ${IMAGE_TAG} passed"
