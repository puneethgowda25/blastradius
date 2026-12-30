"""The web app. With login settings, every /api route needs a signed-in user of the allowed domain."""

import html
import logging
import os
import re
from pathlib import Path
from typing import Literal

from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from google.api_core.exceptions import GoogleAPICallError, PermissionDenied
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

from app import gemini
from app.auth import GoogleLogin, LoginRefused, allowed_email, email_from_claims
from app.collector import collect
from app.config import AuthSettings, Settings
from app.graph import ACCOUNT_TYPE, find_dependencies
from app.projects import readable_projects
from app.regions import list_regions, region_report
from app.report import build_report
from app.tables import list_tables, table_report

STATIC = Path(__file__).parent / "static"
PROJECT_ID = r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$"
log = logging.getLogger("blastradius")



def current_user(request: Request) -> str:
    if request.app.state.auth is None:
        return "local"
    email = request.session.get("email", "")
    if not allowed_email(email, request.app.state.auth.allowed_domain):
        raise HTTPException(401, "Please sign in again.")
    return email


api = APIRouter(prefix="/api", dependencies=[Depends(current_user)])


class Question(BaseModel):
    project: str = Field(pattern=PROJECT_ID)
    kind: Literal["account", "table", "region"] = "account"
    target: str = Field(default="", max_length=200)
    question: str = Field(default="", max_length=500)


def problem(status: int, message: str, setup: str = "") -> JSONResponse:
    return JSONResponse({"message": message, "setup": setup}, status_code=status)


def setup_commands(project: str) -> str:
    agent = os.getenv("AGENT_EMAIL", "AGENT_EMAIL")
    return (f"gcloud services enable cloudasset.googleapis.com --project={project}\n"
            f"gcloud projects add-iam-policy-binding {project} "
            f'--member="serviceAccount:{agent}" --role="roles/cloudasset.viewer"')


def denied(request, error):
    project = getattr(request.state, "project", "PROJECT")
    return problem(403, f"Could not read {project}, so nothing was checked. "
                        "Ask the project owner to run these commands.", setup_commands(project))


def google_failed(request, error):
    log.warning("Google API error: %s", error)
    return problem(502, "Google Cloud did not answer, so nothing was checked. Try again.")


def account_emails(assets) -> list[str]:
    return sorted(a.data["email"] for a in assets if a.asset_type == ACCOUNT_TYPE and "email" in a.data)


@api.get("/me")
def me(user: str = Depends(current_user)):
    return {"email": user}


@api.get("/projects")
def projects():
    default = Settings.from_env().host_project
    try:
        found = readable_projects()
    except Exception as error:  # the list is a convenience; the default still works
        log.warning("Could not list projects: %s", error)
        found = []
    return {"default": default, "projects": sorted(set(found) | {default})}


def targets_in(assets) -> dict[str, list[str]]:
    return {"account": account_emails(assets), "table": list_tables(assets), "region": list_regions(assets)}


def make_report(kind: str, target: str, assets, policies) -> dict | None:
    if kind == "table":
        return table_report(target, assets, policies)
    if kind == "region":
        return region_report(target.lower(), assets)
    impact = find_dependencies(target, assets, policies)
    return build_report(target, impact) if impact.found else None


@api.get("/targets")
def targets(project: str, request: Request):
    if not re.match(PROJECT_ID, project):
        return problem(422, "That is not a valid project ID.")
    request.state.project = project
    assets, _ = collect(project)
    return targets_in(assets)


@api.post("/ask")
def ask(body: Question, request: Request):
    request.state.project = body.project
    assets, policies = collect(body.project)

    kind, target = body.kind, body.target.strip()
    if not target:
        picked = None
        try:
            picked = gemini.read_question(body.question, targets_in(assets))
        except Exception as error:
            log.warning("Gemini could not read the question: %s", error)
        if not picked:
            return problem(422, "I could not tell what you mean. Pick it from the list.")
        kind, target = picked

    report = make_report(kind, target, assets, policies)
    if report is None:
        return problem(404, f"{target} was not found as a {kind} in {body.project}.")
    try:
        report["explanation"] = gemini.explain(report) or None
    except Exception as error:
        log.warning("Gemini could not explain: %s", error)
        report["explanation"] = None
    return report


def create_app(auth: AuthSettings | None, google: GoogleLogin | None = None) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.auth = auth
    # Without login, answer to localhost only, so no other website or machine can reach the data.
    hosts = ["localhost", "127.0.0.1", "testserver"] + (["*.run.app"] if auth else [])
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    app.add_exception_handler(PermissionDenied, denied)
    app.add_exception_handler(GoogleAPICallError, google_failed)
    app.include_router(api)

    @app.get("/")
    def page(request: Request):
        signed_out = auth is not None and not allowed_email(request.session.get("email", ""), auth.allowed_domain)
        return FileResponse(STATIC / ("login.html" if signed_out else "index.html"))

    if auth is None:
        return app

    google = google or GoogleLogin(auth.client_id, auth.client_secret)
    app.add_middleware(SessionMiddleware, secret_key=auth.session_secret, session_cookie="blastradius",
                       max_age=8 * 3600, same_site="lax", https_only=auth.public_url.startswith("https"))

    @app.get("/login")
    async def login(request: Request):
        return await google.redirect(request, f"{auth.public_url}/auth/callback")

    @app.get("/auth/callback")
    async def callback(request: Request):
        try:
            email = email_from_claims(await google.claims(request), auth.allowed_domain)
        except (LoginRefused, OAuthError) as error:
            request.session.clear()
            reason = str(error) if isinstance(error, LoginRefused) else "Sign-in did not finish."
            return HTMLResponse(f"<p>{html.escape(reason)}</p><p><a href='/'>Try again</a></p>", 403)
        request.session.clear()
        request.session["email"] = email
        log.info("signed in: %s", email)
        return RedirectResponse("/", 303)

    @app.get("/logout")
    def logout(request: Request):
        request.session.clear()
        return RedirectResponse("/", 303)

    return app


app = create_app(AuthSettings.from_env())
