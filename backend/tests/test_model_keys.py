"""The dev site's model calls go out on its own Requesty key (REQUESTY_API_KEY_DEV), so its spend
shows apart from the live game's; without that key, both sites use REQUESTY_API_KEY."""

import asyncio

import httpx
import pytest

from punland_api import limits
from punland_api.config import Settings
from punland_api.model import RequestyModel, model_from_settings

MESSAGES = [{"role": "user", "content": "Hi."}]


def keys_seen(seen: list[str]) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["authorization"])
        if request.url.path.endswith("/messages"):
            return httpx.Response(200, json={"content": [{"type": "text", "text": "{}"}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    return httpx.MockTransport(handle)


async def call(model: RequestyModel, site: str | None) -> None:
    with limits.charging("account", site):
        await model(MESSAGES)


@pytest.mark.parametrize("effort", ["low", "off"])
def test_each_site_calls_on_its_own_key(effort: str) -> None:
    seen: list[str] = []
    model = RequestyModel(
        "prod-key",
        "m",
        "https://router.example/v1",
        keys_seen(seen),
        effort=effort,
        cat_options_model="",
        dev_api_key="dev-key",
    )
    asyncio.run(call(model, "dev"))
    asyncio.run(call(model, "prod"))
    asyncio.run(call(model, None))
    assert seen == ["Bearer dev-key", "Bearer prod-key", "Bearer prod-key"]


def test_without_a_dev_key_the_dev_site_uses_the_main_one() -> None:
    seen: list[str] = []
    model = RequestyModel(
        "prod-key", "m", "https://router.example/v1", keys_seen(seen), effort="low"
    )
    asyncio.run(call(model, "dev"))
    assert seen == ["Bearer prod-key"]


def test_the_dev_key_comes_from_its_own_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REQUESTY_API_KEY", "prod-key")
    monkeypatch.setenv("REQUESTY_API_KEY_DEV", "dev-key")
    settings = Settings.from_env()
    assert settings.requesty_api_key_dev == "dev-key"
    assert "dev-key" not in repr(settings)
    model = model_from_settings(settings)
    assert isinstance(model, RequestyModel)
    assert model._key() == "prod-key"
