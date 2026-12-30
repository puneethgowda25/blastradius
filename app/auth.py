"""Sign in with Google. Only accounts of one Google Workspace domain (ALLOWED_DOMAIN) get in.

The "hd" claim is checked because anyone can register a personal Google account with a
company email address; only real Workspace accounts carry hd, and Google signs it.
"""

from authlib.integrations.starlette_client import OAuth

class LoginRefused(Exception):
    """Google signed the user in, but this app does not accept the account."""


def allowed_email(email: str, domain: str) -> bool:
    return email.endswith(f"@{domain}")


def email_from_claims(claims: dict, domain: str) -> str:
    email = (claims.get("email") or "").lower()
    if claims.get("email_verified") is not True or claims.get("hd") != domain or not allowed_email(email, domain):
        raise LoginRefused(f"Sign in with your @{domain} company account.")
    return email


class GoogleLogin:
    def __init__(self, client_id: str, client_secret: str):
        oauth = OAuth()
        oauth.register("google", client_id=client_id, client_secret=client_secret,
                       server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
                       client_kwargs={"scope": "openid email"})
        self._google = oauth.google

    async def redirect(self, request, redirect_uri: str):
        return await self._google.authorize_redirect(request, redirect_uri, prompt="select_account")

    async def claims(self, request) -> dict:
        token = await self._google.authorize_access_token(request)
        return dict(token["userinfo"])
