"""Request limits per client address, the daily model budget, storage ceilings, bounded memory."""

import asyncio
import gc
import json
import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date as dt_date
from pathlib import Path

import pytest
from accounts import settings as make_settings
from accounts import signed_in
from fastapi.testclient import TestClient

from punland_api import dialogue_store, limits, saves
from punland_api.app import create_app
from punland_api.config import Settings
from punland_api.conversation import Conversation

SAVE = {"version": 1, "room": "pub-interior"}
OPTIONS = ["I like your hat.", "Nice night for it.", "Is that a new door?"]


def player() -> dict[str, str]:
    return signed_in()


class CountingModel:
    def __init__(self) -> None:
        self.calls = 0

    async def __call__(self, messages: object, **_: object) -> str:
        self.calls += 1
        return json.dumps({"line": "Hm.", "options": OPTIONS})


def scope(client: str, headers: dict[str, str]) -> dict:
    return {
        "type": "http",
        "client": (client, 1234),
        "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
    }


# --- Which client a request is from


def test_off_railway_the_socket_address_is_the_client() -> None:
    address = limits.ClientAddress(None)
    assert address.of(scope("198.51.100.7", {"X-Real-IP": "203.0.113.1"})) == "198.51.100.7"


def test_on_railway_the_edge_header_is_the_client() -> None:
    address = limits.ClientAddress("X-Real-IP")
    assert address.of(scope("10.0.0.1", {"X-Real-IP": "203.0.113.1"})) == "203.0.113.1"
    # Without the header, the socket address.
    assert address.of(scope("10.0.0.1", {})) == "10.0.0.1"


def test_cloudflare_names_the_client_only_when_the_request_came_through_it() -> None:
    # The rule while no proxy key is set.
    address = limits.ClientAddress("X-Real-IP")
    via_cloudflare = {"X-Real-IP": "172.68.1.2", "CF-Connecting-IP": "203.0.113.5"}
    assert address.of(scope("10.0.0.1", via_cloudflare)) == "203.0.113.5"
    direct = {"X-Real-IP": "198.51.100.9", "CF-Connecting-IP": "203.0.113.5"}
    assert address.of(scope("10.0.0.1", direct)) == "198.51.100.9"
    # A malformed CF-Connecting-IP leaves the Cloudflare address.
    bad = {"X-Real-IP": "172.68.1.2", "CF-Connecting-IP": "nope"}
    assert address.of(scope("10.0.0.1", bad)) == "172.68.1.2"


def test_with_the_proxy_key_players_behind_cloudflare_are_counted_one_by_one() -> None:
    address = limits.ClientAddress("X-Real-IP", proxy_key="k")

    def client(named: str) -> str:
        headers = {
            "X-Punland-Proxy-Key": "k",
            "X-Real-IP": "172.68.1.2",
            "CF-Connecting-IP": named,
        }
        return address.of(scope("10.0.0.1", headers))

    assert client("203.0.113.5") == "203.0.113.5"
    assert client("203.0.113.6") == "203.0.113.6"


@pytest.mark.parametrize("key", [{}, {"X-Punland-Proxy-Key": "wrong"}])
@pytest.mark.parametrize("named", ["203.0.113.5", "203.0.113.6", "nope"])
def test_without_the_proxy_key_a_caller_cannot_choose_its_client(
    key: dict[str, str], named: str
) -> None:
    address = limits.ClientAddress("X-Real-IP", proxy_key="k")
    # Railway may repeat CF-Connecting-IP in X-Real-IP, so neither can be believed.
    headers = {**key, "X-Real-IP": named, "CF-Connecting-IP": named}
    assert address.of(scope("10.0.0.1", headers)) == limits.UNVERIFIED


def test_with_a_proxy_key_set_direct_callers_are_counted_by_the_edge_header() -> None:
    address = limits.ClientAddress("X-Real-IP", proxy_key="k")
    assert address.of(scope("10.0.0.1", {"X-Real-IP": "198.51.100.9"})) == "198.51.100.9"


def test_the_proxy_key_comes_from_the_environment_and_is_not_shown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PUNLAND_PROXY_KEY", "a-proxy-key")
    settings = Settings.from_env()
    assert settings.proxy_key == "a-proxy-key"
    assert "a-proxy-key" not in repr(settings)


def test_ipv6_clients_are_counted_per_48() -> None:
    address = limits.ClientAddress(None)
    one = address.of(scope("2001:db8:1:2::1", {}))
    other = address.of(scope("2001:db8:1:ffff::9", {}))
    assert one == other == "2001:db8:1::/48"
    assert address.of(scope("2001:db8:2:2::1", {})) == "2001:db8:2::/48"


# --- Rates


def test_rate_limiter_allows_a_burst_then_refills() -> None:
    now = [0.0]
    limiter = limits.RateLimiter(burst=2, per_minute=60, clock=lambda: now[0])
    assert [limiter.take("a") for _ in range(3)] == [True, True, False]
    assert limiter.take("b") is True
    now[0] = 1.0
    assert limiter.take("a") is True
    assert limiter.take("a") is False


def test_rate_limiter_memory_is_bounded() -> None:
    limiter = limits.RateLimiter(burst=1, per_minute=1, max_keys=3)
    for i in range(10):
        limiter.take(str(i))
    assert len(limiter._buckets) == 3


def test_daily_counter_resets_and_is_bounded() -> None:
    import datetime as dt

    day = [dt.date(2026, 12, 3)]
    counter = limits.DailyCounter(per_day=2, max_keys=2, today=lambda: day[0])
    assert [counter.take("a") for _ in range(3)] == [True, True, False]
    counter.take("b")
    counter.take("c")
    assert len(counter._used) == 2
    day[0] = dt.date(2026, 12, 4)
    assert counter.take("a") is True


def test_chat_turns_are_limited_per_client() -> None:
    app = create_app(make_settings(), model=CountingModel())
    with TestClient(app) as client:
        me = player()
        body = {"character": "cop", "reply": None}
        codes = [
            client.post("/dialogue/turn", headers=me, json=body).status_code for _ in range(22)
        ]
        assert codes[:20] == [200] * 20
        assert codes[20:] == [429, 429]
        # Another client is not affected.
        other = TestClient(app, client=("198.51.100.2", 50000))
        assert other.post("/dialogue/turn", headers=me, json=body).status_code == 200


def test_naming_a_new_client_each_time_does_not_get_around_the_limit() -> None:
    settings = make_settings(edge_header="X-Real-IP", proxy_key="k")
    body = {"character": "cop", "reply": None}
    with TestClient(create_app(settings, model=CountingModel())) as client:
        me = player()

        def turn(named: str, **key: str) -> int:
            headers = {**me, **key, "X-Real-IP": named, "CF-Connecting-IP": named}
            return client.post("/dialogue/turn", headers=headers, json=body).status_code

        codes = [turn(f"203.0.113.{i}") for i in range(21)]
        assert codes == [200] * 20 + [429]
        # A player who came through our own proxy is not affected.
        assert turn("203.0.113.99", **{"X-Punland-Proxy-Key": "k"}) == 200


def test_moving_about_one_network_does_not_get_around_the_request_limit() -> None:
    # Scenario: Many addresses of one network (Limits per account).
    # The bucket never refills, so a slow run can't earn a request back.
    twice = limits.Rule(frozenset({"POST"}), "/dialogue/turn", limits.RateLimiter(2, 0))
    app = create_app(make_settings(), model=CountingModel(), rules=[twice])
    body = {"character": "cop", "reply": None}
    with TestClient(app):
        codes = [
            TestClient(app, client=(f"2001:db8:1:{i}::1", 50000))
            .post("/dialogue/turn", headers=player(), json=body)
            .status_code
            for i in range(3)
        ]
    assert codes == [200, 200, 429]


def test_a_refusal_carries_cors_headers_and_preflights_do_not_count() -> None:
    origin = {"Origin": "https://punland.interstellarai.net"}
    with TestClient(create_app(make_settings(), model=CountingModel())) as client:
        preflight = {**origin, "Access-Control-Request-Method": "POST"}
        for _ in range(20):
            assert client.options("/dialogue/turn", headers=preflight).status_code == 200
        body = {"character": "cop", "reply": None}
        for _ in range(20):
            client.post("/dialogue/turn", headers={**player(), **origin}, json=body)
        res = client.post("/dialogue/turn", headers={**player(), **origin}, json=body)
    assert res.status_code == 429
    assert res.headers["access-control-allow-origin"] == origin["Origin"]


def test_save_writes_and_reads_are_limited_per_client(tmp_path: Path) -> None:
    # The per-account limit is set out of the way: this is the per-address one.
    settings = make_settings(
        database_url=f"sqlite:///{tmp_path}/saves.db",
        account_save_burst=100,
        account_saves_per_minute=100,
    )
    with TestClient(create_app(settings)) as client:
        me = player()
        puts = [client.put("/saves", headers=me, json=SAVE).status_code for _ in range(31)]
        gets = [client.get("/saves", headers=me).status_code for _ in range(31)]
    assert puts[:30] == [204] * 30 and puts[30] == 429
    assert gets[:30] == [200] * 30 and gets[30] == 429


# --- The model budget


def test_the_day_budget_falls_back_to_the_canned_line() -> None:
    model = CountingModel()
    settings = make_settings(daily_model_calls=3)
    with TestClient(create_app(settings, model=model, rules=[])) as client:
        answers = [
            client.post(
                "/dialogue/turn", headers=player(), json={"character": "cop", "reply": None}
            ).json()
            for _ in range(5)
        ]
    assert model.calls == 3
    assert [a["ended"] for a in answers] == [False, False, False, True, True]
    # The game goes on: the conversation ends with the character's canned line.
    assert answers[-1]["line"].strip()


def test_one_client_spends_only_its_share_of_the_budget() -> None:
    model = CountingModel()
    settings = make_settings(client_model_calls=2)
    app = create_app(settings, model=model, rules=[])
    body = {"character": "cop", "reply": None}
    with TestClient(app) as client:
        mine = [client.post("/dialogue/turn", headers=player(), json=body).json() for _ in range(3)]
        other = TestClient(app, client=("198.51.100.2", 50000))
        theirs = other.post("/dialogue/turn", headers=player(), json=body).json()
    assert [a["ended"] for a in mine] == [False, False, True]
    assert theirs["ended"] is False


def test_moving_about_one_network_does_not_get_a_new_share_of_the_budget() -> None:
    # Scenario: Many addresses of one network (Limits per account).
    app = create_app(make_settings(client_model_calls=2), model=CountingModel(), rules=[])
    body = {"character": "cop", "reply": None}

    def reason(address: str) -> str | None:
        caller = TestClient(app, client=(address, 50000))
        return caller.post("/dialogue/turn", headers=player(), json=body).json().get("reason")

    with TestClient(app):
        assert [reason(f"2001:db8:1:{i}::1") for i in range(3)] == [None, None, "budget"]
        assert reason("2001:db8:2::1") is None


def test_every_model_call_is_charged() -> None:
    # A turn that calls the model twice uses two of the budget.
    model = CountingModel()
    total = limits.DailyCounter(3)
    budgeted = limits.BudgetedModel(model, total=total, per_client=limits.DailyCounter(100))

    async def turn_with_two_calls() -> None:
        await budgeted([])
        await budgeted([])

    asyncio.run(turn_with_two_calls())
    asyncio.run(budgeted([]))
    with pytest.raises(limits.BudgetSpent):
        asyncio.run(budgeted([]))
    assert model.calls == 3


# --- Storage ceilings


@pytest.fixture
def small(tmp_path: Path) -> Iterator[TestClient]:
    settings = make_settings(database_url=f"sqlite:///{tmp_path}/saves.db", max_saves=2)
    with TestClient(create_app(settings, rules=[])) as client:
        yield client


def test_past_the_ceiling_new_players_are_refused_and_old_ones_keep_saving(
    small: TestClient,
) -> None:
    first, second, third = player(), player(), player()
    assert small.put("/saves", headers=first, json=SAVE).status_code == 204
    assert small.put("/saves", headers=second, json=SAVE).status_code == 204
    assert small.put("/saves", headers=third, json=SAVE).status_code == 507
    assert small.get("/saves", headers=third).status_code == 204
    later = {**SAVE, "room": "opening"}
    assert small.put("/saves", headers=first, json=later).status_code == 204
    assert small.get("/saves", headers=first).json() == later


def test_the_byte_ceiling_refuses_new_players(tmp_path: Path) -> None:
    settings = make_settings(database_url=f"sqlite:///{tmp_path}/saves.db", max_storage_bytes=100)
    with TestClient(create_app(settings, rules=[])) as client:
        first = player()
        assert client.put("/saves", headers=first, json={"pad": "x" * 200}).status_code == 204
        assert client.put("/saves", headers=player(), json=SAVE).status_code == 507
        assert client.put("/saves", headers=first, json=SAVE).status_code == 204


def test_one_client_starts_only_so_many_new_players_a_day(tmp_path: Path) -> None:
    settings = make_settings(database_url=f"sqlite:///{tmp_path}/saves.db")
    with TestClient(create_app(settings, rules=[])) as client:
        codes = [client.put("/saves", headers=player(), json=SAVE).status_code for _ in range(21)]
    assert codes[:20] == [204] * 20 and codes[20] == 429


def test_past_the_ceiling_a_new_conversation_is_kept_in_memory(tmp_path: Path) -> None:
    settings = make_settings(database_url=f"sqlite:///{tmp_path}/saves.db", max_storage_bytes=1)
    model = CountingModel()
    with TestClient(create_app(settings, model=model, rules=[])) as client:
        me, other = player(), player()
        # First conversation fits while empty, filling the 1-byte ceiling; its next reply must
        # still update the stored row.
        assert (
            client.post(
                "/dialogue/turn", headers=me, json={"character": "cop", "reply": None}
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/dialogue/turn", headers=me, json={"character": "cop", "reply": "Tell me more."}
            ).status_code
            == 200
        )
        # Once full, a new conversation stays in memory while turns keep working.
        first = client.post(
            "/dialogue/turn", headers=other, json={"character": "cop", "reply": None}
        )
        again = client.post(
            "/dialogue/turn", headers=other, json={"character": "cop", "reply": "New player."}
        )
        assert first.status_code == again.status_code == 200
        assert again.json()["line"] == "Hm."
        me_data = client.get("/account/data", headers=me).json()
        other_data = client.get("/account/data", headers=other).json()
    assert me_data["conversations_not_stored"] == []
    assert any(
        entry.get("text") == "Tell me more."
        for entry in me_data["conversations"][0]["state"]["history"]
    )
    assert other_data["conversations"] == []
    assert any(
        entry.get("text") == "New player."
        for entry in other_data["conversations_not_stored"][0]["state"]["history"]
    )


def test_simultaneous_new_saves_respect_the_byte_ceiling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = saves.upsert

    def slow(*args: object) -> None:
        time.sleep(0.05)
        real(*args)

    monkeypatch.setattr(saves, "upsert", slow)
    app = create_app(
        make_settings(database_url=f"sqlite:///{tmp_path}/s.db", max_storage_bytes=100),
        rules=[],
    )
    with TestClient(app) as client, ThreadPoolExecutor(12) as pool:
        codes = list(
            pool.map(
                lambda _: (
                    client.put("/saves", headers=player(), json={"pad": "x" * 200}).status_code
                ),
                range(12),
            )
        )
    assert sorted(codes) == [204] + [507] * 11


# --- Bounded memory


def test_conversation_locks_go_once_unused() -> None:
    store = dialogue_store.DialogueStore(lambda: None)

    async def turns() -> None:
        for _ in range(100):
            async with store.lock(uuid.uuid4(), "cop"):
                pass

    asyncio.run(turns())
    gc.collect()
    assert len(store._locks) == 0


def test_a_held_lock_is_shared() -> None:
    store = dialogue_store.DialogueStore(lambda: None)
    me = uuid.uuid4()
    held = store.lock(me, "cop")
    assert store.lock(me, "cop") is held


def test_in_memory_conversations_are_bounded() -> None:
    store = dialogue_store.DialogueStore(lambda: None, max_in_memory=3)

    async def puts() -> None:
        for _ in range(10):
            await store.put(uuid.uuid4(), "cop", Conversation())

    asyncio.run(puts())
    assert len(store._memory) == 3


def test_turn_allowance_is_bounded() -> None:
    allowance = dialogue_store.TurnAllowance(per_day=5, max_players=4)
    for _ in range(10):
        allowance.take(uuid.uuid4())
    assert len(allowance.live._used) == 4


# --- Headers


def test_security_headers(client: TestClient) -> None:
    res = client.get("/health")
    assert res.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["content-security-policy"] == "frame-ancestors 'none'"
    assert "cache-control" not in res.headers


def test_sign_in_and_save_responses_are_never_cached() -> None:
    rules = [limits.Rule(frozenset({"PUT"}), "/saves", limits.RateLimiter(1, 1))]
    with TestClient(create_app(make_settings(), rules=rules)) as client:
        signed_out = client.get("/saves")
        client.put("/saves")
        answers = {
            200: client.get("/auth/config"),
            401: signed_out,
            429: client.put("/saves"),
        }
    for status, res in answers.items():
        assert res.status_code == status
        assert res.headers["cache-control"] == "no-store"
        assert res.headers["content-security-policy"] == "frame-ancestors 'none'"


def test_an_account_spends_only_its_model_calls_whatever_its_turns_or_address() -> None:
    # A turn may call the model more than once (a quick failure is tried again), so the
    # account's turns alone don't bound its calls: they are counted per account too.
    calls = 0

    async def failing(messages: object, **_: object) -> str:
        nonlocal calls
        calls += 1
        raise ValueError("not an answer")

    settings = make_settings(account_model_calls=4, account_turns_per_day=100)
    app = create_app(settings, model=failing, rules=[])
    me = signed_in("same-account")
    body = {"character": "cop", "reply": "Hello?"}
    with TestClient(app) as client:
        first = [client.post("/dialogue/turn", headers=me, json=body).json() for _ in range(2)]
        elsewhere = TestClient(app, client=("198.51.100.7", 50000))
        later = elsewhere.post("/dialogue/turn", headers=me, json=body).json()
        song = elsewhere.post(
            "/song/compose",
            headers=me,
            json={"picks": [{"id": "cop", "name": "The cop", "kind": "character"}]},
        ).json()
    assert calls == 4
    assert [a["reason"] for a in first] == ["unavailable", "unavailable"]
    assert later["reason"] == "budget"
    assert song == {"lines": None}


def test_another_account_still_has_its_model_calls() -> None:
    model = CountingModel()
    app = create_app(make_settings(account_model_calls=1), model=model, rules=[])
    body = {"character": "cop", "reply": "Hello?"}
    with TestClient(app) as client:
        mine = [client.post("/dialogue/turn", headers=player(), json=body) for _ in range(1)]
        spent = client.post("/dialogue/turn", headers=signed_in("a"), json=body).json()
        spent_again = client.post("/dialogue/turn", headers=signed_in("a"), json=body).json()
        theirs = client.post("/dialogue/turn", headers=signed_in("b"), json=body).json()
    assert mine[0].status_code == 200
    assert "reason" not in spent
    assert spent_again["reason"] == "budget"
    assert "reason" not in theirs


def test_a_restart_does_not_hand_out_the_days_model_calls_again(tmp_path: Path) -> None:
    # The budgets are counted in memory; the day's counts for everyone and per account are kept
    # in the database, so a deploy or a restart picks them up where they were.
    model = CountingModel()
    db = f"sqlite:///{tmp_path}/saves.db"
    body = {"character": "cop", "reply": "Hello?"}
    me = signed_in("kept-account")

    def app(**more: int) -> TestClient:
        return TestClient(create_app(make_settings(database_url=db, **more), model=model, rules=[]))

    with app(daily_model_calls=3) as client:
        first = [
            client.post("/dialogue/turn", headers=player(), json=body).json() for _ in range(2)
        ]
    with app(daily_model_calls=3) as client:
        again = [
            client.post("/dialogue/turn", headers=player(), json=body).json() for _ in range(2)
        ]
    assert [a.get("reason") for a in first + again] == [None, None, None, "budget"]
    assert model.calls == 3

    with app(account_model_calls=1) as client:
        assert "reason" not in client.post("/dialogue/turn", headers=me, json=body).json()
    with app(account_model_calls=1) as client:
        assert client.post("/dialogue/turn", headers=me, json=body).json()["reason"] == "budget"


def test_neither_a_restart_nor_deleting_hands_out_the_days_turns_again(tmp_path: Path) -> None:
    # Scenarios: A deploy in the middle of the day (Limits per account); Deleting doesn't reset
    # the day's limits (Deleting your data).
    db = f"sqlite:///{tmp_path}/saves.db"
    me = signed_in("kept-turns")

    def app() -> TestClient:
        settings = make_settings(database_url=db, account_turns_per_day=1)
        return TestClient(create_app(settings, model=CountingModel(), rules=[]))

    def reason(client: TestClient) -> str | None:
        body = {"character": "cop", "reply": "Hello?"}
        return client.post("/dialogue/turn", headers=me, json=body).json().get("reason")

    with app() as client:
        assert reason(client) is None
    with app() as client:
        assert reason(client) == "turns"
        kept = client.get("/account/data", headers=me).json()["model_calls"]
        assert [row["calls"] for row in kept if row["key"].startswith("turns:")] == [1]
        assert client.delete("/account/data", headers=me).status_code == 204
    with app() as client:
        assert reason(client) == "turns"


def test_only_todays_model_calls_are_kept(tmp_path: Path) -> None:
    from punland_api import saves, usage

    engine = saves.connect(f"sqlite:///{tmp_path}/saves.db")
    saves.migrate(engine)
    yesterday, today = dt_date(2026, 12, 3), dt_date(2026, 12, 4)
    usage.save(engine, yesterday, {"total": 900})
    usage.save(engine, today, {"total": 5, "account:a": 2})
    usage.save(engine, today, {"total": 3})
    assert usage.load(engine, yesterday) == {}
    # A smaller count (another container's, during a deploy) never lowers a stored one.
    assert usage.load(engine, today) == {"total": 5, "account:a": 2}
    engine.dispose()


def test_every_count_is_kept_when_the_counters_per_account_are_full(tmp_path: Path) -> None:
    from punland_api import saves, usage

    engine = saves.connect(f"sqlite:///{tmp_path}/saves.db")
    saves.migrate(engine)
    today = dt_date(2026, 12, 4)
    accounts = [str(uuid.uuid4()) for _ in range(20_000)]
    counts = {"total": 5} | {f"{kind}:{a}": 1 for kind in ("account", "turns") for a in accounts}
    usage.save(engine, today, counts)
    assert usage.load(engine, today) == counts
    engine.dispose()
