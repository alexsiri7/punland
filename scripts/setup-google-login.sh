#!/usr/bin/env bash
# Turns on "Sign in with Google" for Punland (openspec/specs/accounts/spec.md).
#
#   scripts/setup-google-login.sh
#
# Punland signs in with Annie's Google OAuth client, so Annie's dev-site collaborator check can
# verify the same tokens. The client id is public; there is no client secret in this flow
# (Google's OpenID Connect redirect with response_type=id_token). What this needs from you is two
# lists pasted into the client in the Google Cloud console, and the consent screen published;
# the script then sets the client id on the API (Railway) and checks it took.
#
# The API's own session secret (PUNLAND_SESSION_SECRET) is already set on Railway. Nothing goes
# in Cloudflare Pages or GitHub: the site reads the client id from the API (GET /auth/config).
set -euo pipefail

RAILWAY_PROJECT=d8e46b03-6be9-4bbd-a206-91bbdde15d9a   # punland
RAILWAY_SERVICE=api
RAILWAY_ENV=production
API=https://punland-api.interstellarai.net
# Annie's client (public). Read from Doppler when it can be, so it can't drift from Annie's.
DEFAULT_CLIENT_ID=102584585211-hm5ted946hfsve0lsufooj4s0e6a74a2.apps.googleusercontent.com
if command -v doppler >/dev/null 2>&1; then
  DEFAULT_CLIENT_ID=$(doppler secrets get GOOGLE_CLIENT_ID --project word-coach-annie --config prd --plain 2>/dev/null || echo "$DEFAULT_CLIENT_ID")
fi
GCP_PROJECT=${DEFAULT_CLIENT_ID%%-*}

bold() { printf '\n\033[1m%s\033[0m\n' "$*"; }
pause() { read -r -p "Press Enter when done... " _; }

bold "1. Open the OAuth client in the Google Cloud console"
echo "   https://console.cloud.google.com/auth/clients/${DEFAULT_CLIENT_ID}?project=${GCP_PROJECT}"
echo "   (if that page doesn't open: https://console.cloud.google.com/apis/credentials?project=${GCP_PROJECT}"
echo "    and pick the Web client whose id is ${DEFAULT_CLIENT_ID})"

bold "2. Under 'Authorised JavaScript origins', ADD these (keep Annie's as they are):"
cat <<'EOF'
   https://punland.interstellarai.net
   https://punland-dev.pages.dev
   http://localhost:5173
   http://localhost
EOF

bold "3. Under 'Authorised redirect URIs', ADD these, with the trailing slash (keep Annie's):"
cat <<'EOF'
   https://punland.interstellarai.net/
   https://punland-dev.pages.dev/
   http://localhost:5173/
EOF
echo "   Then Save. Google says changes can take 5 minutes to a few hours to apply."
pause

bold "4. Check the consent screen is published, so anyone can sign in (not only test users)"
echo "   https://console.cloud.google.com/auth/audience?project=${GCP_PROJECT}"
echo "   'Publishing status' must say 'In production'. If it says 'Testing', press 'Publish app'."
echo "   (The consent screen shows this project's app name and logo, i.e. Annie's branding.)"
pause

bold "5. The client id"
read -r -p "   Client id [${DEFAULT_CLIENT_ID}]: " CLIENT_ID
CLIENT_ID=${CLIENT_ID:-$DEFAULT_CLIENT_ID}
if [[ ! $CLIENT_ID =~ ^[0-9]+-[a-z0-9]+\.apps\.googleusercontent\.com$ ]]; then
  echo "   That doesn't look like a Google OAuth client id." >&2
  exit 1
fi
if [[ $CLIENT_ID != "$DEFAULT_CLIENT_ID" ]]; then
  echo "   Note: this isn't Annie's client. The dev site's collaborator check verifies tokens against"
  echo "   Annie's GOOGLE_CLIENT_ID, so dev sign-in will refuse everyone until Annie accepts it too."
fi

bold "6. Setting GOOGLE_CLIENT_ID on the API (Railway redeploys it)"
railway variables -p "$RAILWAY_PROJECT" -s "$RAILWAY_SERVICE" -e "$RAILWAY_ENV" --set "GOOGLE_CLIENT_ID=${CLIENT_ID}"

bold "7. Waiting for the API to serve it"
for _ in $(seq 1 60); do
  got=$(curl -fsS "${API}/auth/config" 2>/dev/null || true)
  if [[ $got == *"$CLIENT_ID"* ]]; then
    echo "   ${API}/auth/config -> ${got}"
    bold "Done. Sign in at https://punland.interstellarai.net and https://punland-dev.pages.dev"
    exit 0
  fi
  sleep 10
done
echo "   The API doesn't serve the client id yet (last answer: ${got:-none}). Check the deploy on Railway." >&2
exit 1
