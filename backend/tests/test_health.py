import re
from pathlib import Path

import pytest
from accounts import settings
from fastapi.testclient import TestClient

from punland_api.app import create_app
from punland_api.config import DEFAULT_ORIGINS, DEV_ORIGINS


def test_health_ok(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_cors_allows_production_site(client: TestClient) -> None:
    res = client.get("/health", headers={"Origin": "https://punland.interstellarai.net"})
    assert res.headers["access-control-allow-origin"] == "https://punland.interstellarai.net"
    assert "access-control-allow-credentials" not in res.headers


def test_cors_allows_pages_previews(client: TestClient) -> None:
    origin = "https://feat-scaffold.punland.pages.dev"
    res = client.get("/health", headers={"Origin": origin})
    assert res.headers["access-control-allow-origin"] == origin


def test_cors_allows_android_app_origin_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    from punland_api.config import Settings

    monkeypatch.setenv("PUNLAND_ENV", "production")
    monkeypatch.delenv("PUNLAND_CORS_ORIGINS", raising=False)
    monkeypatch.delenv("PUNLAND_DEV_ORIGINS", raising=False)
    prod_settings = Settings.from_env()
    assert "https://localhost" in prod_settings.cors_origins
    assert "https://localhost" not in prod_settings.dev_origins
    assert "https://punland-dev-app.interstellarai.net" in prod_settings.cors_origins
    assert "https://punland-dev-app.interstellarai.net" in prod_settings.dev_origins
    prod = TestClient(create_app(prod_settings))
    res = prod.get("/health", headers={"Origin": "https://localhost"})
    assert res.headers["access-control-allow-origin"] == "https://localhost"
    assert prod.app.state.auth.site("https://localhost") == "prod"
    dev_res = prod.get("/health", headers={"Origin": "https://punland-dev-app.interstellarai.net"})
    assert (
        dev_res.headers["access-control-allow-origin"]
        == "https://punland-dev-app.interstellarai.net"
    )
    assert prod.app.state.auth.site("https://punland-dev-app.interstellarai.net") == "dev"
    # The dev app's former origin, under a domain not known to be the owner's.
    former = "https://dev.punland.app"
    assert former not in prod_settings.cors_origins
    assert former not in prod_settings.dev_origins
    former_res = prod.get("/health", headers={"Origin": former})
    assert "access-control-allow-origin" not in former_res.headers


def test_the_dev_android_app_runs_under_a_dev_origin() -> None:
    # The app's hostname is set in the frontend; a drift would refuse the dev app's sign-ins.
    config_ts = (Path(__file__).parents[2] / "frontend/capacitor.config.ts").read_text()
    hostname = re.search(r"^export const DEV_APP_HOSTNAME = '(.*)';$", config_ts, re.M)[1]
    assert f"https://{hostname}" in DEFAULT_ORIGINS
    assert f"https://{hostname}" in DEV_ORIGINS


def test_cors_rejects_other_origins(client: TestClient) -> None:
    res = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in res.headers


def test_production_hides_docs() -> None:
    prod = TestClient(create_app(settings(environment="production")))
    assert prod.get("/docs").status_code == 404
    assert prod.get("/openapi.json").status_code == 404


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/me"),
        ("POST", "/auth/signout"),
        ("GET", "/editor/ping"),
        ("POST", "/editor/rooms/opening/publish"),
    ],
)
def test_owner_sign_in_and_editor_are_gone(client: TestClient, method: str, path: str) -> None:
    # Issue #131: the owner sign-in and the in-game editor moved out of the game.
    assert client.request(method, path).status_code == 404
