"""One result shape for accounts, tables and regions, read by the page and by Gemini."""

from app.models import Impact, Use
from app.ranker import rank

ACCOUNT_BLIND_SPOTS = ["Copied service account keys", "Credentials written into code",
                       "Use from other projects", "Roles inherited from the folder or organisation"]


def use_rows(ranked: list[tuple[str, Use]], name=lambda use: use.short_name) -> list[dict]:
    return [{"level": level, "name": name(use), "kind": use.asset_type.split("/")[-1],
             "service": use.asset_type.split(".")[0], "state": use.state, "public": use.public,
             "evidence": use.field}
            for level, use in ranked]


def fact(title: str, items: list[str], empty: str) -> dict:
    return {"title": title, "items": items, "empty": empty}


def build_report(email: str, impact: Impact) -> dict:
    return {
        "kind": "account",
        "action": "delete this service account",
        "target": email,
        "noun": "account",
        "uses": use_rows(rank(impact.uses)),
        "unchecked": impact.unchecked,
        "legend": ["High: running", "Medium: runs later", "Low: stopped"],
        "facts": [
            fact("Access it holds",
                 [f"{g.role} on {g.resource.rsplit('/', 1)[-1]}" for g in impact.roles],
                 "No direct roles found"),
            fact("Who can act as it", [f"{g.member} ({g.role})" for g in impact.actors],
                 "Nobody found in this project"),
        ],
        "blind_spots": ACCOUNT_BLIND_SPOTS,
        "note": f"Also seen in {len(impact.past)} past records (builds, old revisions, backups).",
    }
