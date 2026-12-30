"""Settings from the environment (.env when running locally)."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    host_project: str  # where Gemini runs; also the project selected by default
    location: str
    model: str

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        host = os.getenv("GOOGLE_CLOUD_PROJECT", "")
        if not host:
            raise RuntimeError("GOOGLE_CLOUD_PROJECT is not set. Copy .env.example to .env.")
        return cls(host, os.getenv("GOOGLE_CLOUD_LOCATION", "global"),
                   os.getenv("GEMINI_MODEL", "gemini-3.8-flash"))


@dataclass(frozen=True)
class AuthSettings:
    client_id: str
    client_secret: str      # from Secret Manager on Cloud Run
    session_secret: str     # signs the login cookie
    public_url: str         # where Google sends the user back to
    allowed_domain: str     # the only Workspace domain that may sign in

    @classmethod
    def from_env(cls) -> "AuthSettings | None":
        """None means "no login", which is only allowed on your own machine."""
        load_dotenv()
        on_cloud_run = bool(os.getenv("K_SERVICE"))
        if not os.getenv("OAUTH_CLIENT_SECRET") and not on_cloud_run:
            return None
        names = ("OAUTH_CLIENT_ID", "OAUTH_CLIENT_SECRET", "SESSION_SECRET", "PUBLIC_URL", "ALLOWED_DOMAIN")
        missing = [n for n in names if not os.getenv(n)]
        if missing:
            raise RuntimeError(f"Login is not configured, missing: {', '.join(missing)}")
        if len(os.environ["SESSION_SECRET"]) < 32:
            raise RuntimeError("SESSION_SECRET needs at least 32 characters.")
        return cls(*(os.environ[n] for n in names[:3]), os.environ["PUBLIC_URL"].rstrip("/"),
                   os.environ["ALLOWED_DOMAIN"].strip().lower())
