import shutil
from importlib.resources import files
from pathlib import Path

import pytest
from characters_fixture import with_fixture_characters
from fastapi.testclient import TestClient

import punland_api.characters
from punland_api.app import create_app
from punland_api.config import Settings

#: Sheets the backend's own tests talk to (the bouncer), which the game doesn't have: the story
#: sync owns content/characters/ and drops any sheet Annie doesn't export.
FIXTURES = Path(__file__).parent / "fixtures" / "characters"


@pytest.fixture(autouse=True)
def test_characters(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The game's sheets plus the test fixtures', where load_characters reads them."""
    root = tmp_path_factory.mktemp("punland_api")
    sheets = root / "content" / "characters"
    shutil.copytree(Path(str(files("punland_api") / "content" / "characters")), sheets)
    for sheet in FIXTURES.glob("*.json"):
        shutil.copy(sheet, sheets / sheet.name)
    monkeypatch.setattr(punland_api.characters, "files", lambda _package: root)


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(Settings.from_env()))


@pytest.fixture(autouse=True)
def fixture_characters(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every app a test builds talks with the test-only characters too (characters_fixture)."""
    monkeypatch.setattr("punland_api.app.load_characters", with_fixture_characters)
