#!/usr/bin/env bash
# Creates the agent's identity and read-only access. Safe to re-run.
# Usage: bash scripts/setup_cloud.sh            (everything except the OAuth client secret)
#        bash scripts/setup_cloud.sh secret     (asks for the OAuth client secret, hidden)
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
P="${GOOGLE_CLOUD_PROJECT:?set it in .env}"
SA="blastradius-agent@${P}.iam.gserviceaccount.com"

secret() {
  gcloud secrets describe "$1" --project "$P" >/dev/null 2>&1 ||
    gcloud secrets create "$1" --project "$P" --replication-policy automatic >/dev/null
  gcloud secrets add-iam-policy-binding "$1" --project "$P" --member "serviceAccount:$SA" \
    --role roles/secretmanager.secretAccessor --condition None >/dev/null
}
add_version() { gcloud secrets versions add "$1" --project "$P" --data-file=- >/dev/null; }

if [[ "${1:-}" == "secret" ]]; then
  read -rsp "Paste the OAuth client secret (hidden), then Enter: " VALUE; echo
  [[ -n "$VALUE" ]] || { echo "Nothing entered."; exit 1; }
  printf '%s' "$VALUE" | add_version blastradius-oauth-client-secret
  echo "Stored."; exit 0
fi

gcloud iam service-accounts describe "$SA" --project "$P" >/dev/null 2>&1 ||
  gcloud iam service-accounts create blastradius-agent --project "$P" \
    --display-name "BlastRadius agent (read-only)"
gcloud iam roles describe blastRadiusGeminiCaller --project "$P" >/dev/null 2>&1 ||
  gcloud iam roles create blastRadiusGeminiCaller --project "$P" --title "BlastRadius Gemini caller" \
    --permissions aiplatform.endpoints.predict --stage GA >/dev/null
for ROLE in roles/cloudasset.viewer "projects/$P/roles/blastRadiusGeminiCaller"; do
  gcloud projects add-iam-policy-binding "$P" --member "serviceAccount:$SA" --role "$ROLE" \
    --condition None --quiet >/dev/null
done
secret blastradius-oauth-client-secret
secret blastradius-session-key
if ! gcloud secrets versions list blastradius-session-key --project "$P" --filter state=ENABLED \
     --format 'value(name)' | grep -q .; then
  python3 -c "import secrets; print(secrets.token_urlsafe(48), end='')" | add_version blastradius-session-key
fi
echo "Roles held by $SA:"
gcloud projects get-iam-policy "$P" --flatten 'bindings[].members' \
  --filter "bindings.members:serviceAccount:$SA" --format 'value(bindings.role)'
