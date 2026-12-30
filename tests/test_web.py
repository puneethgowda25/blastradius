from fastapi.testclient import TestClient
from google.api_core.exceptions import PermissionDenied

from app import main
from app.models import Asset

SA = "billing@demo.iam.gserviceaccount.com"
ASSETS = [
    Asset("//iam/sa/1", "iam.googleapis.com/ServiceAccount", {"email": SA, "uniqueId": "1"}),
    Asset("//run/services/api", "run.googleapis.com/Service", {"serviceAccount": SA}),
]
client = TestClient(main.app)


def fake(monkeypatch, explain=lambda report: "It stops.", picked=SA):
    monkeypatch.setattr(main, "collect", lambda project: (ASSETS, []))
    monkeypatch.setattr(main.gemini, "explain", explain)
    monkeypatch.setattr(main.gemini, "read_question", lambda q, accounts: picked)


def ask(**body):
    return client.post("/api/ask", json={"project": "demo-project", **body})


def test_picked_account_returns_ranked_report(monkeypatch):
    fake(monkeypatch)
    data = ask(account=SA).json()
    assert [(u["level"], u["name"]) for u in data["uses"]] == [("HIGH", "api")]
    assert data["explanation"] == "It stops."


def test_typed_question_uses_the_account_gemini_picked(monkeypatch):
    fake(monkeypatch)
    assert ask(question="what breaks if billing goes?").json()["account"] == SA


def test_unclear_question_asks_the_user_to_pick(monkeypatch):
    fake(monkeypatch, picked=None)
    response = ask(question="what about tables?")
    assert response.status_code == 422 and "pick" in response.json()["message"].lower()


def test_gemini_failure_still_returns_the_list(monkeypatch):
    def boom(report):
        raise RuntimeError("quota")
    fake(monkeypatch, explain=boom)
    data = ask(account=SA).json()
    assert data["explanation"] is None and len(data["uses"]) == 1


def test_unreadable_project_shows_setup_commands(monkeypatch):
    def denied(project):
        raise PermissionDenied("no")
    monkeypatch.setattr(main, "collect", denied)
    response = ask(account=SA)
    assert response.status_code == 403
    assert "roles/cloudasset.viewer" in response.json()["setup"]


def test_bad_project_id_is_rejected(monkeypatch):
    fake(monkeypatch)
    response = client.post("/api/ask", json={"project": "a/../b", "account": SA})
    assert response.status_code == 422
