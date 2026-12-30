import os

# Tests must not pick up login settings from a developer's .env (load_dotenv never overrides these).
os.environ["OAUTH_CLIENT_SECRET"] = ""
os.environ.pop("K_SERVICE", None)
os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "demo-project")
