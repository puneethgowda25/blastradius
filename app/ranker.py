"""Orders dependencies by fixed rules, most critical first."""

from app.models import Use

LEVELS = {"running": "HIGH", "configured": "MEDIUM", "stopped": "LOW"}
ORDER = ["HIGH", "MEDIUM", "LOW"]


def rank(uses: list[Use]) -> list[tuple[str, Use]]:
    ranked = [(LEVELS[u.state], u) for u in uses]
    return sorted(ranked, key=lambda item: (ORDER.index(item[0]), not item[1].public, item[1].name))
