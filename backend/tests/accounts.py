"""Signed-in test players: settings with a session secret, and the headers of a session.

Most tests are about something else than signing in, so they skip Google and take a session
straight from auth.issue. test_auth.py signs in the real way, against a fake Google JWKS.
"""

import functools
import uuid

from punland_api import auth
from punland_api.config import Settings

SECRET = "test-session-secret-0123456789abcdef"  # noqa: S105 (a test value)
CLIENT_ID = "test-client.apps.googleusercontent.com"

# Settings for a test app: sign-in set up, with a fake client id and the test secret.
settings = functools.partial(
    Settings,
    google_client_id=CLIENT_ID,
    google_client_secret="test-client-secret",  # noqa: S106 (a test value)
    session_secret=SECRET,
)


def signed_in(sub: str | None = None, site: str = auth.PROD) -> dict[str, str]:
    """Headers for a request from the Google account `sub` (a new one when None)."""
    account = auth.Account(sub=sub or str(uuid.uuid4()), site=site)
    token, _ = auth.issue(SECRET, account, hours=1)
    headers = {"Authorization": f"Bearer {token}"}
    if site == auth.DEV:
        headers["Origin"] = "https://punland-dev.pages.dev"
    return headers
