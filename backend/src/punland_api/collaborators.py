"""Who may sign in on the dev site: Annie's collaborators, asked of Annie itself.

Annie keeps the list (its ALLOWED_EMAILS), so there is one list, not a copy here. The API
passes Annie the Google ID token the person just signed in with; Annie checks it is genuine
(it is issued for the same Google client) and answers only whether that account is on the
list. The token is the credential, so no secret is shared between the apps, and Annie tells a
caller nothing about any account but the one whose token it holds.

Fails closed: Annie down, slow, or answering anything but {"allowed": true} refuses the sign-in.
"""

import logging

import httpx

ANNIE_ORIGIN = "https://annie.interstellarai.net"
CHECK_PATH = "/api/auth/google/collaborator"

log = logging.getLogger(__name__)


class Collaborators:
    def __init__(
        self,
        origin: str = ANNIE_ORIGIN,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 5.0,
    ) -> None:
        self._url = origin.rstrip("/") + CHECK_PATH
        self._transport = transport
        self._timeout = timeout

    async def allowed(self, credential: str) -> bool:
        try:
            async with httpx.AsyncClient(
                transport=self._transport, timeout=self._timeout, follow_redirects=False
            ) as client:
                res = await client.post(self._url, json={"credential": credential})
        except httpx.HTTPError as error:
            log.warning("collaborator check failed: %s", type(error).__name__)
            return False
        if res.status_code != 200:
            log.warning("collaborator check answered %s", res.status_code)
            return False
        try:
            return res.json().get("allowed") is True
        except (ValueError, AttributeError):
            return False
