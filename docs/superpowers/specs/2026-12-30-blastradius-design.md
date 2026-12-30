# BlastRadius design (2026-12-30)

## Intent
Nobody knows what will break before a resource is deleted or changed. An engineer
asks, for example, "what breaks if this service account is deleted?" and gets the
affected resources in plain language, most critical first. Ready by 25 January 2027.

## Goals
- Version 1: service accounts, checked one project at a time. The page lists the projects the agent can read.
- Then BigQuery tables (views and dashboards that read them), then regions.
- Every item in an answer carries its evidence.

## Non-goals
- Changing or deleting anything.
- Analysis across projects or a whole organisation in one answer.
- Open-source replacement stack (Steampipe, vLLM, Knative).

## Anti-goals
- Saying or implying that something is "safe to delete".
- Listing a dependency that Gemini made up.

## Constraints
- Read-only: the app's service account gets viewer roles plus only what is needed to call Gemini.
- Desktop browser.
- Blind spots are stated in every answer: copied service account keys, credentials
  in code, and resources or projects that were not collected.

## Approaches
| Approach | Gain | Cost |
|---|---|---|
| Live lookup when asked (chosen) | Fresh answers, no database | Slower on large projects |
| Scheduled export to BigQuery | Fast, keeps history | Stale answers, more setup |

Live lookup was chosen as the simpler fit for one project. If it is too slow, cache results.

## Parts
| Part | Does | Uses |
|---|---|---|
| Question reader | Turns a question into resource + action | Gemini |
| Collector | Fetches facts | Cloud Asset Inventory, IAM policy search |
| Graph builder | Links resources in memory | code |
| Ranker | Orders by fixed rules (running and public first, paused last) | code |
| Explainer | Writes the plain-language answer from the ranked list only | Gemini |
| Web page | Question box, resource picker, result list | Cloud Run |

## Service account questions
1. What runs as it: Cloud Run services and jobs, VMs, functions, scheduler jobs.
2. What access it holds: IAM policy search.
3. Who can act as it: the IAM policy on the account itself.

## Login
- As in ProjectTour: public Cloud Run URL, Google sign-in checked by the app, the company domain accounts only.
- No page or endpoint returns project data without sign-in. The service stays private until login works.
- Every signed-in user can query every project the agent can read.

## Known gap
Asset Inventory does not record which account a scheduled query or transfer runs as
(found on a test project, 2026-12-30). Each one is listed as unchecked. BigQuery job
history would show it, but needs an extra role; not decided.

## Errors
- If the project is not set up (API off or role missing), say so and show the setup commands. Never answer "nothing depends on it".
- A source that fails or is denied appears under "what I couldn't check"; the rest is still shown.
- A resource that is not found, or an unclear question, gets a request to pick from the list.
- If Gemini fails, the ranked list is shown without the explanation.

## Testing
- Unit tests for the graph builder and ranker on saved sample data.
- Existing resources in the test project whose dependencies are already known; the answer must list all of them. No new test resources.

## Calls left to the builder
- Python with FastAPI, one Cloud Run service.
- Gemini through Vertex AI, model name set in configuration.

## Phases
| Phase | By | Result |
|---|---|---|
| 1. Collector, graph, ranker, run locally | 8 Jan | Correct list in the terminal |
| 2. Gemini and web page, run locally | 13 Jan | Ask a question, get an answer |
| 3. Deploy to Cloud Run with login | 17 Jan | Signed-in users can use it |
| 4. Tables, then regions if time allows | 22 Jan | Wider coverage |
| 5. Testing and demo | 25 Jan | Ready to show |
