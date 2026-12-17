#!/usr/bin/env bash
# Run the Playwright console E2E suite against the running Docker Compose stack.
# Copies the one-time seed credentials out of the private secrets volume into a temp file (never printed, deleted afterwards).
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
docker compose cp backend:/var/lib/wdsim-secrets/seed-credentials.json "$tmp/creds.json" >/dev/null
export WD_E2E_CREDENTIALS_FILE="$tmp/creds.json"
cd frontend
npx playwright test "$@"
