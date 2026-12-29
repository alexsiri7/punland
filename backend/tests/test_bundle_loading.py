"""Acceptance tests for openspec/specs/bundle-loading/spec.md, the backend's side (#149).

A turn may name its game: {"game": <id>, "character": <id>, ...}. Tune Story's sheets are
packaged with the backend; another game's are read from its bundle on the production site,
https://punland.interstellarai.net/bundles/<game>/, here served by an httpx MockTransport
given to the app as create_app(settings, bundles=BundleSheets(transport=...)).
"""

import json
import re
from pathlib import Path

import httpx
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api.app import create_app
from punland_api.bundles import GAME_ID, GAME_ID_MAX, KEY_MAX, TTL, BundleSheets
from punland_api.characters import load_characters

PLAYER = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")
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
    """The production site, serving `files` by their path under bundles/.

    A path in `broken` drops the connection instead.
    """

    def __init__(self, files: dict[str, object] = LIGHTHOUSE) -> None:
        self.files = dict(files)
        self.broken: set[str] = set()
        self.requested: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.requested.append(url)
        path = url.removeprefix(SITE)
        if path in self.broken:
            raise httpx.ReadError("connection reset", request=request)
        if path in self.files:
            body = self.files[path]
            return httpx.Response(
                200, content=body if isinstance(body, bytes) else json.dumps(body)
            )
        return httpx.Response(404)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def bundle_client(model: FakeModel, site: Site, clock: Clock | None = None) -> TestClient:
    transport = httpx.MockTransport(site.handler)
    bundles = BundleSheets(transport=transport, clock=clock or Clock())
    return TestClient(create_app(settings(), model=model, bundles=bundles))


def with_sheets(game: str, sheets: dict[str, object]) -> dict[str, object]:
    """A bundle for `game` whose manifest lists `sheets`, a sheet's contents by its file name."""
    manifest = {
        "game": game,
        "name": game,
        "schemaVersion": "1.0",
        "files": [f"characters/{name}" for name in sheets],
    }
    return {
        f"{game}/manifest.json": manifest,
        **{f"{game}/characters/{name}": data for name, data in sheets.items()},
    }


def post(client: TestClient, body: dict) -> httpx.Response:
    sent = {"state": {"plan": {}}, **body}
    if "state" in body and isinstance(body["state"], dict) and "plan" not in body["state"]:
        sent["state"] = {"plan": {}, **body["state"]}
    return client.post("/dialogue/turn", headers=PLAYER, json=sent)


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
    cop = load_characters()["cop"].sheet
    for body in [{"character": "cop"}, {"game": "tune-story", "character": "cop"}]:
        assert post(client, body).status_code == 200
        assert cop in system_prompt(model)
    assert site.requested == []


def test_a_republished_bundle_is_read_again() -> None:
    # Requirement: Loading a bundle. A bundle published again, with no backend deploy, is the
    # one its characters talk from once the cached copy is old.
    site = Site()
    clock = Clock()
    model = FakeModel()
    client = bundle_client(model, site, clock)
    post(client, {"game": "lighthouse", "character": "keeper"})
    asked = len(site.requested)

    site.files["lighthouse/characters/keeper.json"] = sheet("Keeper", "You love the foghorn now.")
    clock.now = TTL - 1
    post(client, {"game": "lighthouse", "character": "keeper"})
    assert KEEPER_SHEET in system_prompt(model)
    assert len(site.requested) == asked

    clock.now = TTL + 1
    post(client, {"game": "lighthouse", "character": "keeper"})
    assert "You love the foghorn now." in system_prompt(model)
    assert len(site.requested) > asked


def test_a_broken_sheet_leaves_the_others_talking() -> None:
    # Requirement: Loading a bundle. One sheet that can't be read is that character's
    # problem only: the bundle's other characters still talk from theirs.
    site = Site(
        with_sheets(
            "reef",
            {
                "keeper.json": sheet("Keeper", KEEPER_SHEET),
                "diver.json": {"name": "Diver", "canned": "Glub.", "goal": "Swim."},
                "crab.json": b"{not json",
                "gull.json": sheet("Gull", "You steal chips."),
            },
        )
    )
    site.broken.add("reef/characters/gull.json")
    model = FakeModel()
    client = bundle_client(model, site)
    for character in ["diver", "crab", "gull"]:
        assert post(client, {"game": "reef", "character": character}).status_code == 404
    assert post(client, {"game": "reef", "character": "keeper"}).status_code == 200
    assert KEEPER_SHEET in system_prompt(model)


def test_a_character_too_long_to_remember_is_left_out() -> None:
    # Requirement: Loading a bundle. A conversation is stored under "<game>/<character>", which
    # must fit the conversations table; a character whose key wouldn't is left out of its game.
    game = "a-very-long-game-name"
    fits = "c" * (KEY_MAX - len(game) - 1)
    too_long = fits + "x"
    site = Site(
        with_sheets(
            game,
            {
                f"{fits}.json": sheet("Fits", "Short enough."),
                f"{too_long}.json": sheet("Long", "Too long."),
            },
        )
    )
    model = FakeModel()
    client = bundle_client(model, site)
    assert post(client, {"game": game, "character": too_long}).status_code == 404
    assert post(client, {"game": game, "character": fits}).status_code == 200
    assert "Short enough." in system_prompt(model)


def test_a_bundle_loads_game_wide_says_lines() -> None:
    # Requirement: The game in words (#530, schema 1.44). A bundle's content/says.json is loaded
    # alongside its character sheets and told to every character when named in `state.plan.says`.
    from punland_api.facts import condition_id

    humming = "Folk on Gull Rock are humming the cat's tune."
    when = [{"stat": "score", "atLeast": 600}]
    files = {
        "lighthouse/manifest.json": {
            "game": "lighthouse",
            "name": "The Lighthouse",
            "schemaVersion": "1.44",
            "files": [
                "content/worlds.json",
                "content/says.json",
                "characters/keeper.json",
                "characters/bartender.json",
            ],
        },
        "lighthouse/content/says.json": {"says": [{"when": when, "text": humming}]},
        "lighthouse/characters/keeper.json": sheet("Keeper", KEEPER_SHEET),
        "lighthouse/characters/bartender.json": sheet("Bartender", BARTENDER_SHEET),
    }
    model = FakeModel()
    client = bundle_client(model, Site(files))
    assert (
        post(
            client,
            {
                "game": "lighthouse",
                "character": "keeper",
                "state": {"stats": {"score": 50}, "plan": {"says": []}},
            },
        ).status_code
        == 200
    )
    assert humming not in system_prompt(model)
    for character in ("keeper", "bartender"):
        assert (
            post(
                client,
                {
                    "game": "lighthouse",
                    "character": character,
                    "state": {"stats": {"score": 600}, "plan": {"says": [condition_id(when)]}},
                },
            ).status_code
            == 200
        )
        assert f"- {humming}" in system_prompt(model)


def test_the_frontend_refuses_the_game_ids_the_backend_refuses() -> None:
    # The frontend refuses a bundle whose game id this backend would not answer turns for, with
    # its own copy of the rule; a drift would load a bundle whose characters never speak.
    manifest_ts = (Path(__file__).parents[2] / "frontend/src/content/manifest.ts").read_text()
    assert re.search(r"^const GAME_ID = /(.*)/;$", manifest_ts, re.M)[1] == GAME_ID
    assert re.search(r"^const GAME_ID_MAX = (\d+);$", manifest_ts, re.M)[1] == str(GAME_ID_MAX)
