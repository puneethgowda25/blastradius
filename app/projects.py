"""Projects the agent can see, for the page's project list. Read-only."""

import google.auth
from google.auth.transport.requests import AuthorizedSession

SEARCH_URL = "https://cloudresourcemanager.googleapis.com/v3/projects:search"


def readable_projects() -> list[str]:
    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    session = AuthorizedSession(credentials)
    ids, params = [], {"pageSize": 100}
    while len(ids) < 200:
        response = session.get(SEARCH_URL, params=params, timeout=20)
        response.raise_for_status()
        data = response.json()
        ids += [p["projectId"] for p in data.get("projects", []) if p.get("state", "ACTIVE") == "ACTIVE"]
        if not data.get("nextPageToken"):
            break
        params["pageToken"] = data["nextPageToken"]
    return sorted(ids)
