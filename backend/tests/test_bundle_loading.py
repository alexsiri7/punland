"""Acceptance tests for openspec/specs/bundle-loading/spec.md, the backend's side (#149).

A turn may name its game: {"game": <id>, "character": <id>, ...}. Tune Story's sheets are
packaged with the backend; another game's are read from its bundle on the production site,
https://punland.interstellarai.net/bundles/<game>/, here served by an httpx MockTransport
given to the app as create_app(settings, bundles=BundleSheets(transport=...)).
"""

import json

import httpx
from fastapi.testclient import TestClient

from punland_api.app import create_app
from punland_api.bundles import BundleSheets
from punland_api.characters import load_characters
from punland_api.config import Settings

PLAYER = {"X-Player-Id": "6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94"}
SITE = "https://punland.interstellarai.net/bundles/"
KEEPER_SHEET = "You keep the lighthouse on Gull Rock and you hate the foghorn."
BARTENDER_SHEET = "You pour seawater cocktails in the lighthouse's tiny bar."


def sheet(name: str, text: str) -> dict:
    return {"name": name, "sheet": text, "canned": f"{name} is busy.", "goal": "Be friends."}


LIGHTHOUSE = {
    "lighthouse/manifest.json": {
        "game": "lighthouse",
        "name": "The Lighthouse",
        "schemaVersion": "1.0",
        "files": ["content/worlds.json", "characters/keeper.json", "characters/bartender.json"],
    },
    "lighthouse/characters/keeper.json": sheet("Keeper", KEEPER_SHEET),
    "lighthouse/characters/bartender.json": sheet("Bartender", BARTENDER_SHEET),
}


class FakeModel:
    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    async def __call__(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        return json.dumps({"line": "Hm.", "options": ["Hi.", "Nice rock.", "Bye."]})


def system_prompt(model: FakeModel) -> str:
    return model.calls[-1][0]["content"]


class Site:
    def __init__(self) -> None:
        self.requested: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.requested.append(url)
        path = url.removeprefix(SITE)
        if path in LIGHTHOUSE:
            return httpx.Response(200, content=json.dumps(LIGHTHOUSE[path]))
        return httpx.Response(404)


def bundle_client(model: FakeModel, site: Site) -> TestClient:
    bundles = BundleSheets(transport=httpx.MockTransport(site.handler))
    return TestClient(create_app(Settings(), model=model, bundles=bundles))


def post(client: TestClient, body: dict) -> httpx.Response:
    return client.post("/dialogue/turn", headers=PLAYER, json=body)


def test_a_bundle_character_speaks_from_its_own_sheet() -> None:
    # Requirement: Loading a bundle. The bundle's character sheets load with it: its
    # character talks from its own sheet.
    model = FakeModel()
    client = bundle_client(model, Site())
    assert post(client, {"game": "lighthouse", "character": "keeper"}).status_code == 200
    assert KEEPER_SHEET in system_prompt(model)


def test_a_bundle_character_with_a_tune_story_id_is_not_tune_storys() -> None:
    # Requirement: Loading a bundle. Another game's bartender is that game's, with its own
    # sheet and its own memory, not Tune Story's.
    model = FakeModel()
    client = bundle_client(model, Site())
    post(client, {"character": "bartender"})
    post(client, {"character": "bartender", "reply": "I play the kazoo, by the way."})

    model.calls.clear()
    assert post(client, {"game": "lighthouse", "character": "bartender"}).status_code == 200
    prompt = system_prompt(model)
    assert BARTENDER_SHEET in prompt
    assert load_characters()["bartender"].sheet not in prompt
    assert not any("kazoo" in message["content"] for message in model.calls[0])


def test_only_the_site_is_asked_for_a_bundle() -> None:
    # Requirement: Loading a bundle. The backend reads a bundle only from the site that
    # publishes it; the request names a game, never an address.
    site = Site()
    client = bundle_client(FakeModel(), site)
    post(client, {"game": "lighthouse", "character": "keeper"})
    assert site.requested
    assert all(url.startswith(SITE + "lighthouse/") for url in site.requested)

    site.requested.clear()
    for game in ["../x", "evil.example", "x/../../y", "lighthouse\n"]:
        assert post(client, {"game": game, "character": "keeper"}).status_code == 422
    assert site.requested == []


def test_a_bundle_that_cannot_be_had() -> None:
    # Requirement: Loading a bundle. A game whose bundle isn't published has no characters
    # to answer, and asking again soon doesn't fetch it again.
    site = Site()
    client = bundle_client(FakeModel(), site)
    assert post(client, {"game": "nowhere", "character": "keeper"}).status_code == 404
    asked = len(site.requested)
    assert post(client, {"game": "nowhere", "character": "keeper"}).status_code == 404
    assert len(site.requested) == asked


def test_no_game_is_tune_story() -> None:
    # Requirement: Loading a bundle. Tune Story's characters are the backend's own.
    site = Site()
    model = FakeModel()
    client = bundle_client(model, site)
    bouncer = load_characters()["bouncer"].sheet
    for body in [{"character": "bouncer"}, {"game": "tune-story", "character": "bouncer"}]:
        assert post(client, body).status_code == 200
        assert bouncer in system_prompt(model)
    assert site.requested == []
