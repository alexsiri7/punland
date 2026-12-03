"""Test-only characters, kept apart from the content Annie owns.

Tune Story's sheets in src/punland_api/content/characters/ are written by story-sync from
Annie, which deletes any sheet Annie no longer has. The tests' conversation partner, the
bouncer, lives in tests/fixtures/characters/ instead, so a story change can't remove it.
"""

import json
from pathlib import Path

from punland_api.characters import Character, character_from, load_characters

FIXTURE_CHARACTERS = Path(__file__).parent / "fixtures" / "characters"


def with_fixture_characters() -> dict[str, Character]:
    """Tune Story's packaged characters plus the test-only ones in fixtures/characters/."""
    characters = load_characters()
    for path in sorted(FIXTURE_CHARACTERS.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        characters[path.stem] = character_from(data, path.stem, path.name)
    return characters
