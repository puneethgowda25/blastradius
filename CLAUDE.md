# BlastRadius

- Read the design in docs/superpowers/specs/ and the status table in README.md first.
- One phase at a time: explain what and why, wait for the go-ahead, then update README.md and this file.
- Read-only towards GCP. Never claim a resource is safe to delete.
- Phase 1 is built (plan in docs/superpowers/plans/). Tests: `.venv/bin/python -m pytest`.
- Test data in tests/ is made up; never commit real project data.
- Scheduled queries' run-as account is not in Asset Inventory: keep reporting them as unchecked.
- Login is the company domain only; every /api route must stay behind it. Deploy with scripts/deploy.sh.
- Page text comes from project data: use textContent, never innerHTML.
- Phase 4: tables come from view SQL only; scheduled query SQL is not in Asset Inventory.
- All five phases are done (README status table). Open idea: a one-permission bigquery.transfers.get role to read scheduled query SQL; add only if asked.
