"""Content packaging invariants: Tune Story's acts, characters, and says stay packaged with the
backend and match frontend/src/content/ byte-for-byte."""

import json
from pathlib import Path

from punland_api.characters import load_characters, load_hints, load_says

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_CONTENT = REPO_ROOT / "backend" / "src" / "punland_api" / "content"
FRONTEND_CONTENT = REPO_ROOT / "frontend" / "src" / "content"
SHARED_FILES = ("acts.json", "characters.json", "says.json")


def test_backend_packages_says_deals_and_hints() -> None:
    says = load_says()
    characters = load_characters()
    hints = load_hints(characters)

    packaged = json.loads((BACKEND_CONTENT / "says.json").read_text(encoding="utf-8"))["says"]
    assert len(says) == len(packaged) > 0
    assert len(hints) > 0
    assert sum(len(c.deals) for c in characters.values()) > 0


def test_backend_content_matches_frontend_content() -> None:
    for filename in SHARED_FILES:
        backend_path = BACKEND_CONTENT / filename
        frontend_path = FRONTEND_CONTENT / filename
        assert backend_path.is_file(), f"missing packaged backend file: {backend_path}"
        assert frontend_path.is_file(), f"missing frontend file: {frontend_path}"
        backend_bytes = backend_path.read_bytes()
        frontend_bytes = frontend_path.read_bytes()
        assert backend_bytes == frontend_bytes, f"{filename} drifted between backend and frontend"
        assert json.loads(backend_bytes.decode("utf-8")) == json.loads(
            frontend_bytes.decode("utf-8")
        )


def test_frontend_sheets_json_matches_packaged_sheets() -> None:
    lists = ("situation", "knowsText", "mustNotReveal", "must_say", "goals", "brief")
    expected: dict[str, dict[str, list[list[dict]]]] = {}
    for sheet_path in sorted((BACKEND_CONTENT / "characters").glob("*.json")):
        sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
        conds: dict[str, list[list[dict]]] = {}
        for key in lists:
            whens = [entry["when"] for entry in sheet.get(key, []) if entry.get("when")]
            if whens:
                conds[key] = whens
        if conds:
            expected[sheet_path.stem] = conds
    sheets_path = FRONTEND_CONTENT / "sheets.json"
    assert sheets_path.is_file(), (
        "missing frontend/src/content/sheets.json; "
        "run `cd frontend && npx vitest run tests/unit/content/sheets.test.ts -u`"
    )
    actual = json.loads(sheets_path.read_text(encoding="utf-8"))
    assert actual == expected, (
        "frontend/src/content/sheets.json drifted from packaged backend sheets; "
        "run `cd frontend && npx vitest run tests/unit/content/sheets.test.ts -u`"
    )


def test_p0_content_invariants() -> None:
    characters = load_characters()

    # crows-pub belongs only to cop (not leaked as common knowledge).
    crows_pub_holders = [
        cid for cid, char in characters.items() if any(k.id == "crows-pub" for k in char.knowledge)
    ]
    assert crows_pub_holders == ["cop"]
    assert next(k for k in characters["cop"].knowledge if k.id == "crows-pub").own is True

    # pub-regular-goat has no stage directions in licked-plate.
    goat_licked = next(t for t in characters["pub-regular-goat"].triggers if t.id == "licked-plate")
    assert goat_licked.line is not None and "*" not in goat_licked.line

    # colonel's 3 Act 4-studio deals have distinct asks strings.
    colonel_asks = [d.asks for d in characters["colonel"].deals]
    assert len(colonel_asks) == 3
    assert len(set(colonel_asks)) == 3

    # Bartender has a name guard in mustNotReveal, and Act 1-3 briefs keep their gates on the sheet.
    bartender = characters["bartender"]
    assert any("name" in p.text.lower() for p in bartender.must_not_reveal)
    assert [b for b in characters["starchy"].brief if {"goal": "clear-name"} in b.when]
    assert [b for b in characters["husk"].brief if {"goal": "play-prime-slot"} in b.when]
    assert [
        g
        for g in characters["shop-owner"].goals
        if {"not": {"flag": "jimi-guitar-redeemed"}} in g.when
    ]
    assert [b for b in bartender.brief if {"flag": "drank-milk"} in b.when]
