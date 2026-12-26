"""Acceptance tests for "Playing from Annie" (openspec/specs/bundle-loading/spec.md), backend side:
a game played straight from Annie on the dev site talks from the sheets in Annie's export, read
with the token the dev site was connected with. Annie is served by an httpx MockTransport."""

import json

import httpx
import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api import auth
from punland_api.annie import TTL, AnnieSheets
from punland_api.app import create_app

# Games from Annie are played on the dev site, by its collaborators.
PLAYER = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94", site=auth.DEV)
TOKEN = "annie_pat_" + "a" * 43
EXPORT = "https://annie.interstellarai.net/api/projects/p1/game/export"
VERSION = "https://annie.interstellarai.net/api/projects/p1/game/version"


def sheet(text: str) -> str:
    return json.dumps(
        {"name": "Barb", "sheet": text, "canned": "Barb is busy.", "goal": "Be friends."}
    )


class Annie:
    def __init__(self, says: list[dict] | None = None) -> None:
        self.text = "You pour drinks at The Three Crows. Draft one."
        self.says = says
        self.requests: list[httpx.Request] = []
        self.revoked = False
        # What Annie answers a token that stands; None when it is out of reach.
        self.status: int | None = 200

    def exports(self) -> int:
        return sum(str(r.url) == EXPORT for r in self.requests)

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.revoked or request.headers.get("authorization") != f"Bearer {TOKEN}":
            return httpx.Response(401, json={"error": "Unauthorized"})
        if self.status is None:
            raise httpx.ConnectError("down", request=request)
        if self.status != 200:
            return httpx.Response(self.status, json={"error": "Unavailable"})
        if str(request.url) == VERSION:
            return httpx.Response(200, json={"version": "v1"})
        if str(request.url) != EXPORT:
            return httpx.Response(404, json={"error": "Not found"})
        files = [
            {"path": "manifest.json", "encoding": "utf8", "content": "{}"},
            {"path": "characters/bartender.json", "encoding": "utf8", "content": sheet(self.text)},
        ]
        if self.says is not None:
            files.append(
                {
                    "path": "content/says.json",
                    "encoding": "utf8",
                    "content": json.dumps({"says": self.says}),
                }
            )
        return httpx.Response(200, json={"files": files, "warnings": []})


class FakeModel:
    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    async def __call__(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        return json.dumps({"line": "Hm.", "options": ["Hi.", "Nice rock.", "Bye."]})


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def client(model: FakeModel, annie: Annie, clock: Clock) -> TestClient:
    sheets = AnnieSheets(transport=httpx.MockTransport(annie.handler), clock=clock)
    return TestClient(create_app(settings(), model=model, annie=sheets))


def turn(c: TestClient, token: str = TOKEN) -> httpx.Response:
    body = {"character": "bartender", "annie": {"project": "p1", "token": token}}
    return c.post("/dialogue/turn", headers=PLAYER, json=body)


def test_a_character_talks_from_its_sheet_in_annie_and_an_edit_shows_soon() -> None:
    model, annie, clock = FakeModel(), Annie(), Clock()
    c = client(model, annie, clock)
    assert turn(c).status_code == 200
    assert "Draft one." in model.calls[-1][0]["content"]
    annie.text = "You pour drinks at The Three Crows. Draft two."
    assert turn(c).status_code == 200
    assert annie.exports() == 1, "a conversation's turns share one read of Annie"
    clock.now += TTL + 1
    assert turn(c).status_code == 200
    assert "Draft two." in model.calls[-1][0]["content"]


def test_a_token_annie_refuses_reaches_no_character() -> None:
    c = client(FakeModel(), Annie(), Clock())
    assert turn(c, "annie_pat_" + "b" * 43).status_code == 404


def test_a_token_revoked_in_annie_reaches_no_character_from_the_next_turn() -> None:
    model, annie, clock = FakeModel(), Annie(), Clock()
    c = client(model, annie, clock)
    assert turn(c).status_code == 200
    annie.revoked = True
    # The clock has not moved: the sheets read a moment ago are still cached.
    assert turn(c).status_code == 404
    assert turn(c).status_code == 404
    assert len(model.calls) == 1


@pytest.mark.parametrize("status", [None, 429, 500])
def test_while_annie_cannot_answer_a_conversation_goes_on_only_until_its_sheets_expire(
    status: int | None,
) -> None:
    annie, clock = Annie(), Clock()
    c = client(FakeModel(), annie, clock)
    assert turn(c).status_code == 200
    annie.status = status
    clock.now = TTL - 1
    assert turn(c).status_code == 200
    assert annie.exports() == 1
    # Counted from when the sheets were read, not from the turn that last used them.
    clock.now = TTL + 1
    assert turn(c).status_code == 404


def test_only_annie_tokens_and_project_ids_are_taken() -> None:
    model, annie = FakeModel(), Annie()
    c = client(model, annie, Clock())
    for ref in [
        {"project": "p1", "token": "not-a-token"},
        {"project": "../admin", "token": TOKEN},
        {"project": "p1/../x", "token": TOKEN},
    ]:
        res = c.post(
            "/dialogue/turn", headers=PLAYER, json={"character": "bartender", "annie": ref}
        )
        assert res.status_code == 422, ref
    assert annie.requests == []


def test_a_game_from_annie_keeps_its_conversations_apart() -> None:
    from punland_api import annie

    assert annie.conversation_key("bartender") == "annie/bartender"


def test_only_the_dev_site_plays_games_from_annie() -> None:
    # A production session doesn't name an Annie project and token: those games are the dev site's.
    annie, clock = Annie(), Clock()
    ref = {"project": "p1", "token": TOKEN}
    prod = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")
    with client(FakeModel(), annie, clock) as c:
        talk = c.post("/dialogue/turn", headers=prod, json={"character": "bartender", "annie": ref})
        song = c.post(
            "/song/compose",
            headers=prod,
            json={"picks": [{"id": "bartender", "name": "B", "kind": "character"}], "annie": ref},
        )
    assert talk.status_code == song.status_code == 403
    assert annie.requests == []


def test_annie_export_loads_game_wide_says_lines() -> None:
    humming = "Folk on the High Street are humming the cat's tune."
    model = FakeModel()
    annie = Annie(says=[{"when": [{"stat": "score", "atLeast": 600}], "text": humming}])
    c = client(model, annie, Clock())
    res = c.post(
        "/dialogue/turn",
        headers=PLAYER,
        json={
            "character": "bartender",
            "annie": {"project": "p1", "token": TOKEN},
            "state": {"stats": {"score": 600}},
        },
    )
    assert res.status_code == 200
    assert f"- {humming}" in model.calls[-1][0]["content"]
