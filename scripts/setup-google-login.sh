#!/usr/bin/env bash
# Turns on "Sign in with Google" for Punland (openspec/specs/accounts/spec.md).
#
#   scripts/setup-google-login.sh
#
# Punland signs in with Annie's Google OAuth client (the authorization-code flow), so Annie's
# dev-site collaborator check verifies the same tokens. The console needs only two redirect URIs,
# no JavaScript origins. The API needs the client id and that client's secret, copied from Annie's
# Railway service (never into the repo). Local development uses the test-only login instead
# (PUNLAND_TEST_LOGIN=1 on a local backend), so there are no localhost entries.
#
# The API's own session secret (PUNLAND_SESSION_SECRET) is set on Railway already. Nothing goes in
# Cloudflare Pages or GitHub: the site reads the client id from the API (GET /auth/config).
set -euo pipefail

RAILWAY_PROJECT=d8e46b03-6be9-4bbd-a206-91bbdde15d9a   # punland
RAILWAY_SERVICE=api
RAILWAY_ENV=production
ANNIE_PROJECT=12353dbf-5c67-4fad-a07d-a11155662b6d     # word-coach-annie
ANNIE_SERVICE=word-coach-annie
API=https://punland-api.interstellarai.net
DEFAULT_CLIENT_ID=102584585211-hm5ted946hfsve0lsufooj4s0e6a74a2.apps.googleusercontent.com
GCP_PROJECT=${DEFAULT_CLIENT_ID%%-*}
REDIRECTS=(https://punland.interstellarai.net/auth/callback https://punland-dev.pages.dev/auth/callback)

bold() { printf '\n\033[1m%s\033[0m\n' "$*"; }
pause() { read -r -p "Press Enter when done... " _; }

bold "1. Open the OAuth client in the Google Cloud console"
echo "   https://console.cloud.google.com/auth/clients/${DEFAULT_CLIENT_ID}?project=${GCP_PROJECT}"

bold "2. Under 'Authorised redirect URIs', ADD these two (keep Annie's; no JavaScript origins needed):"
printf '   %s\n' "${REDIRECTS[@]}"
echo "   Then Save. Google can take a few minutes to apply it."
pause

bold "3. Check the consent screen is published, so anyone can sign in (not only test users)"
echo "   https://console.cloud.google.com/auth/audience?project=${GCP_PROJECT}"
echo "   'Publishing status' must say 'In production'."
pause

bold "4. Checking Google takes both redirect URIs (prompt=none answers back only to a listed one)"
for uri in "${REDIRECTS[@]}"; do
  enc=$(python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$uri")
  to=$(curl -s -o /dev/null -w '%{redirect_url}' \
    "https://accounts.google.com/o/oauth2/v2/auth?client_id=${DEFAULT_CLIENT_ID}&redirect_uri=${enc}&response_type=code&scope=openid&state=x&prompt=none")
  if [[ $to == "$uri"* ]]; then
    echo "   ok: $uri"
  else
    echo "   NOT LISTED YET: $uri (add it, wait a few minutes, run again)" >&2
    exit 1
  fi
done

bold "5. Setting the client id and Annie's client secret on the API (Railway redeploys it)"
railway variables -p "$ANNIE_PROJECT" -s "$ANNIE_SERVICE" -e production --json \
  | python3 -c 'import json, sys; sys.stdout.write(json.load(sys.stdin)["GOOGLE_CLIENT_SECRET"])' \
  | railway variables -p "$RAILWAY_PROJECT" -s "$RAILWAY_SERVICE" -e "$RAILWAY_ENV" \
      --set-from-stdin GOOGLE_CLIENT_SECRET --skip-deploys >/dev/null
railway variables -p "$RAILWAY_PROJECT" -s "$RAILWAY_SERVICE" -e "$RAILWAY_ENV" \
  --set "GOOGLE_CLIENT_ID=${DEFAULT_CLIENT_ID}" >/dev/null

bold "6. Waiting for the API to serve it"
got=""
for _ in $(seq 1 60); do
  got=$(curl -fsS "${API}/auth/config" 2>/dev/null || true)
  if [[ $got == *"$DEFAULT_CLIENT_ID"* ]]; then
    echo "   ${API}/auth/config -> ${got}"
    bold "Done. Sign in at https://punland.interstellarai.net and https://punland-dev.pages.dev"
    exit 0
  fi
  sleep 10
done
echo "   The API doesn't serve the client id yet (last answer: ${got:-none}). Check the deploy on Railway." >&2
exit 1
