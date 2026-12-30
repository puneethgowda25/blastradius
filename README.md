# BlastRadius

Shows what depends on a GCP resource before it is changed or removed. Read-only.

Design: [docs/superpowers/specs/2026-12-30-blastradius-design.md](docs/superpowers/specs/2026-12-30-blastradius-design.md)

## Status
| Phase | Status |
|---|---|
| Design | Approved |
| 1. Collector, graph, ranker (local) | Done |
| 2. Gemini and web page (local) | Done |
| 3. Cloud Run deploy and login | Deployed, waiting for a real sign-in check |
| 4. Tables and regions | Not started |
| 5. Testing and demo | Not started |

## Phase 1: core logic
`app/collector.py` reads Asset Inventory and IAM policies, `app/graph.py` finds what
uses the account, `app/ranker.py` orders it.

    python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python -m pytest
    .venv/bin/python -m scripts.check PROJECT SERVICE_ACCOUNT_EMAIL

Levels: HIGH running, MEDIUM configured to run later, LOW stopped or paused.

Not detected: the account behind scheduled queries and transfers (listed as unchecked),
copied keys, credentials in code, other projects, folder or organisation roles.

## Phase 2: Gemini and web page
    cp .env.example .env        # set GOOGLE_CLOUD_PROJECT
    .venv/bin/uvicorn app.main:app --port 8080

Open http://localhost:8080. Gemini does two things: picks the account a typed question
is about (only from the real list) and explains the facts found. If it fails, the list
still shows. Without login settings it answers to localhost only.

## Phase 3: sign-in and Cloud Run
Only verified Workspace accounts of `ALLOWED_DOMAIN` (set in `.env`) get in (`app/auth.py`). Every signed-in user
can query every project the agent can read.

1. `bash scripts/setup_cloud.sh`: agent account, two roles (`cloudasset.viewer`, a
   one-permission Gemini role), two secrets.
2. In the Cloud Console, Google Auth Platform > Clients, create a Web application client with
   redirect URIs `http://localhost:8080/auth/callback` and
   `https://blastradius-PROJECT_NUMBER.asia-south1.run.app/auth/callback`.
3. Put its ID in `.env`, then `bash scripts/setup_cloud.sh secret`.
4. `bash scripts/deploy.sh`

To let it check another project, its owner enables the Cloud Asset API and grants
`blastradius-agent` `roles/cloudasset.viewer`; then type that project ID on the page.
