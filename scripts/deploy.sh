#!/usr/bin/env bash
# Build and deploy to Cloud Run. The URL is reachable by anyone; the app itself requires
# a company sign-in, and refuses to start on Cloud Run if that is not configured.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
P="${GOOGLE_CLOUD_PROJECT:?set it in .env}"
: "${ALLOWED_DOMAIN:?set it in .env, e.g. example.com}"
: "${OAUTH_CLIENT_ID:?set it in .env (from the Cloud Console OAuth client)}"
REGION=asia-south1
NUMBER="$(gcloud projects describe "$P" --format 'value(projectNumber)')"
URL="https://blastradius-${NUMBER}.${REGION}.run.app"
SA="blastradius-agent@${P}.iam.gserviceaccount.com"

gcloud run deploy blastradius --project "$P" --region "$REGION" --source . \
  --service-account "$SA" --allow-unauthenticated \
  --memory 1Gi --cpu 1 --min-instances 0 --max-instances 1 --timeout 300 \
  --set-secrets "OAUTH_CLIENT_SECRET=blastradius-oauth-client-secret:latest,SESSION_SECRET=blastradius-session-key:latest" \
  --set-env-vars "GOOGLE_CLOUD_PROJECT=$P,GOOGLE_CLOUD_LOCATION=global,GEMINI_MODEL=${GEMINI_MODEL:-gemini-3.8-flash},OAUTH_CLIENT_ID=$OAUTH_CLIENT_ID,PUBLIC_URL=$URL,ALLOWED_DOMAIN=$ALLOWED_DOMAIN,AGENT_EMAIL=$SA" \
  --quiet

echo "Deployed: $URL"
echo "Signed-out API check (expect 401): $(curl -s -o /dev/null -w '%{http_code}' "$URL/api/projects")"
