import pytest
from fastapi.testclient import TestClient

from app.auth import LoginRefused, email_from_claims
from app.config import AuthSettings
from app.main import create_app

GOOD = {"email": "Asha@example.com", "email_verified": True, "hd": "example.com"}


def test_company_account_is_accepted():
    assert email_from_claims(GOOD, "example.com") == "asha@example.com"


@pytest.mark.parametrize("change", [
    {"hd": None},                                                # personal account
    {"email_verified": False},
    {"email": "a@sub.example.com", "hd": "sub.example.com"},       # subdomain
    {"email": "a@other.com"},
    {"hd": "other.com"},
])
def test_everyone_else_is_refused(change):
    with pytest.raises(LoginRefused):
        email_from_claims({**GOOD, **change}, "example.com")


class FakeGoogle:
    def __init__(self, claims):
        self._claims = claims

    async def redirect(self, request, redirect_uri):
        from fastapi.responses import RedirectResponse
        return RedirectResponse(redirect_uri)

    async def claims(self, request):
        return self._claims


def app_with_login(claims=GOOD):
    auth = AuthSettings("id", "secret", "s" * 40, "http://testserver", "example.com")
    return TestClient(create_app(auth, FakeGoogle(claims)))


@pytest.mark.parametrize("call", [
    lambda c: c.get("/api/projects"),
    lambda c: c.get("/api/accounts?project=demo-project"),
    lambda c: c.post("/api/ask", json={"project": "demo-project", "account": "a@b"}),
])
def test_signed_out_gets_no_data(call):
    assert call(app_with_login()).status_code == 401


def test_signed_out_page_is_the_sign_in_page():
    assert "Sign in with Google" in app_with_login().get("/").text


def test_sign_in_then_sign_out():
    client = app_with_login()
    client.get("/login")  # the fake sends us straight to the callback
    assert client.get("/api/me").json() == {"email": "asha@example.com"}
    client.get("/logout")
    assert client.get("/api/me").status_code == 401


def test_refused_account_stays_signed_out():
    client = app_with_login({**GOOD, "hd": "other.com"})
    assert client.get("/login").status_code == 403
    assert client.get("/api/me").status_code == 401


def test_cloud_run_without_login_settings_refuses_to_start(monkeypatch):
    monkeypatch.setenv("K_SERVICE", "blastradius")
    monkeypatch.setenv("OAUTH_CLIENT_ID", "")
    with pytest.raises(RuntimeError):
        AuthSettings.from_env()
