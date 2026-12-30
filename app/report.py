"""Turns an Impact into the plain dictionary that the page and Gemini both read."""

from app.models import Impact
from app.ranker import rank

BLIND_SPOTS = ["Copied service account keys", "Credentials written into code",
               "Use from other projects", "Roles inherited from the folder or organisation"]


def build_report(email: str, impact: Impact) -> dict:
    return {
        "account": email,
        "uses": [{"level": level, "name": use.short_name,
                  "kind": use.asset_type.split("/")[-1], "service": use.asset_type.split(".")[0],
                  "state": use.state, "public": use.public, "evidence": use.field}
                 for level, use in rank(impact.uses)],
        "unchecked": impact.unchecked,
        "roles": [{"role": g.role, "resource": g.resource.rsplit("/", 1)[-1]} for g in impact.roles],
        "actors": [{"member": g.member, "role": g.role} for g in impact.actors],
        "past": len(impact.past),
        "blind_spots": BLIND_SPOTS,
    }
