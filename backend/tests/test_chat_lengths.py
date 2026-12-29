"""Improv chat lengths: the player's reply, the character's line, the history each call is sent."""

import json
import re
from pathlib import Path

import httpx
import pytest
from accounts import settings, signed_in
from fastapi.testclient import TestClient

from punland_api import config, conversation
from punland_api.app import create_app
from punland_api.characters import load_characters
from punland_api.conversation import Conversation, prepare, trim_line
from punland_api.model import RequestyModel

PLAYER = signed_in("6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94")
OPTIONS = ["I like your hat.", "Nice night for it.", "Is that a new door?"]


class Recording:
    def __init__(self, line: str = "Hm.") -> None:
        self.line = line
        self.calls: list[list[dict[str, str]]] = []

    async def __call__(self, messages: list[dict[str, str]], **_: object) -> str:
        self.calls.append(messages)
        return json.dumps({"line": self.line, "options": OPTIONS})


def client(model: Recording) -> TestClient:
    return TestClient(create_app(settings(), model=model, rules=[]))


def test_a_reply_over_the_limit_is_refused() -> None:
    with client(Recording()) as c:
        body = {"character": "cop", "reply": "x" * (config.REPLY_MAX_CHARS + 1)}
        assert c.post("/dialogue/turn", headers=PLAYER, json=body).status_code == 422
        body["reply"] = "x" * config.REPLY_MAX_CHARS
        assert c.post("/dialogue/turn", headers=PLAYER, json=body).status_code == 200


def test_a_long_line_is_cut_at_its_last_full_sentence() -> None:
    line = "First one. Second one! " + "And a third that runs on and on " * 20
    assert trim_line(line, 60) == "First one. Second one!"
    assert trim_line("Short.", 60) == "Short."


def test_a_line_with_no_sentence_end_is_cut_at_a_word() -> None:
    cut = trim_line("word " * 40, 30)
    assert len(cut) <= 30 and cut.endswith("…") and "wor…" not in cut


def test_the_character_says_the_trimmed_line(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(conversation, "LINE_MAX", 40)
    model = Recording("Move along, son. Nothing to see here. " * 5)
    with client(model) as c:
        c.post(
            "/dialogue/turn",
            headers=PLAYER,
            json={"character": "cop", "reply": None, "state": {"plan": {}}},
        )
        res = c.post(
            "/dialogue/turn",
            headers=PLAYER,
            json={"character": "cop", "reply": "Hi.", "state": {"plan": {}}},
        )
    line = res.json()["line"]
    assert len(line) <= 40 and line.endswith(".")


def test_the_prompt_asks_for_short_lines() -> None:
    cop = load_characters()["cop"]
    system = prepare(cop, Conversation(), None).messages[0]["content"]
    assert "Say ONE short sentence, under 120 characters" in system


def test_each_call_is_sent_only_the_last_exchanges(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(conversation, "HISTORY_SENT", 2)
    history = tuple(
        {"speaker": speaker, "text": f"{speaker} {i}"}
        for i in range(10)
        for speaker in ("cat", "character")
    )
    cop = load_characters()["cop"]
    messages = prepare(cop, Conversation(history=history), "Now.").messages
    said = [m["content"] for m in messages[1:]]
    assert said == ["cat 8", "character 8", "cat 9", "character 9", "Now."]


def test_no_history_is_sent_when_set_to_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(conversation, "HISTORY_SENT", 0)
    history = ({"speaker": "cat", "text": "a"}, {"speaker": "character", "text": "b"})
    cop = load_characters()["cop"]
    messages = prepare(cop, Conversation(history=history), "Now.").messages
    assert [m["content"] for m in messages[1:]] == ["Now."]


def test_the_model_is_asked_for_at_most_max_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "MAX_TOKENS", 123)
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    model = RequestyModel("key", "m", transport=httpx.MockTransport(handler), effort="low")
    import asyncio

    asyncio.run(model([{"role": "user", "content": "hi"}]))
    assert sent[0]["max_tokens"] == 123


def test_a_long_line_is_cut_at_its_first_sentences_not_the_hard_limit() -> None:
    # Requirement: characters answer in about one line (play-test 2026-12-10).
    first = "Grab a broom and the mop, kid: the cellar won't sweep itself."
    rest = "And then the kegs want rolling, and the glasses, which want a good long "
    line = f"{first} {rest}hot soapy washing before all the doors open."
    assert len(line) > conversation.SOFT_MAX
    assert trim_line(line) == first


def test_the_cat_is_new_in_punland_only_while_he_hardly_knows_anyone() -> None:
    from punland_api.facts import GameFacts

    assert "new in Punland" in conversation.the_cat(GameFacts())
    known = GameFacts(talked=["bartender", "cop", "mayor"])
    assert "new in Punland" not in conversation.the_cat(known)


def test_the_cat_is_an_adult_in_every_prompt() -> None:
    # Requirement: Paws is in his mid-twenties (owner, 2026-12-25); Act 4 can end in a romance.
    from punland_api.facts import GameFacts

    known = GameFacts(talked=["bartender", "cop", "mayor"])
    for prompt in (conversation.the_cat(GameFacts()), conversation.the_cat(known)):
        assert "mid-twenties" in prompt
    source = Path(conversation.__file__).parent
    for path in sorted(source.rglob("*.py")):
        assert "teenage" not in path.read_text().lower(), path.name
    # The sheets are the model's too, and come from Annie. Charli D'Emu-lio is a teenage emu, and
    # Kurt Cobb-ain smells like teen popcorn.
    for path in sorted((source / "content").rglob("*.json")):
        text = path.read_text().lower()
        if path.stem == "charli-d-emu-lio":
            text = text.replace("teenage grey-brown emu", "").replace("teenage emu", "")
        assert not re.search(r"\bteen(age|aged|ager|agers|s)\b", text), path.name


def test_a_musician_is_told_the_band_line_up_and_where_the_cat_is() -> None:
    # Requirement: characters know who is in the band (play-test 2026-12-10: Elvis claimed he was).
    from test_deals import ELVIS

    from punland_api.facts import GameFacts, Story

    facts = GameFacts(story=Story(band=[], at="The Three Crows"))
    system = prepare(ELVIS, Conversation(), "Hi!", facts=facts).messages[0]["content"]
    assert "The cat's band right now: nobody yet" in system
    assert "The cat is at: The Three Crows" in system
