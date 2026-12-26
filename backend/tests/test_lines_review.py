"""The obvious-lines review (punland-lines): every stored line is collected with its context, a
judge's flags come back on the right lines, and accepted lines are left out."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from punland_api.evals import lines


def _content(tmp_path: Path) -> Path:
    rooms = tmp_path / "rooms"
    rooms.mkdir()
    (rooms / "studio.json").write_text(
        json.dumps(
            {
                "id": "studio",
                "hotspots": [
                    {
                        "id": "mic",
                        "name": "Microphone",
                        "target": {"node": "mic"},
                        "interactions": [
                            {
                                "verb": "look",
                                "effects": [
                                    {"say": "Ten minutes. Long enough to remember why."},
                                    {"give": "contract"},
                                    {"say": "Sing it like you mean it.", "by": "colonel"},
                                ],
                            }
                        ],
                    }
                ],
            }
        )
    )
    (tmp_path / "characters.json").write_text(
        json.dumps({"characters": [{"id": "colonel", "name": "The Colonel"}]})
    )
    (tmp_path / "items.json").write_text(
        json.dumps({"items": {"milk": {"name": "Milk", "noUse": "It's for drinking."}}})
    )
    return tmp_path


def test_collects_every_stored_line_with_its_speaker(tmp_path: Path) -> None:
    groups = lines.collect(_content(tmp_path))
    said = {(line.speaker, line.text) for g in groups for line in g.lines}
    assert said == {
        ("Paws", "Ten minutes. Long enough to remember why."),
        ("The Colonel", "Sing it like you mean it."),
        ("Paws", "It's for drinking."),
    }
    studio = next(g for g in groups if g.file == "rooms/studio.json")
    assert any("give" in beat for beat in studio.beats)
    assert "Microphone" in studio.where


class Judge:
    def __init__(self) -> None:
        self.calls: list[list[dict[str, Any]]] = []

    async def __call__(self, messages: list[dict[str, Any]], **_: Any) -> str:
        self.calls.append(messages)
        line_id = "rooms/studio.json/hotspots/0/interactions/0/effects/0"
        flag = {"id": f"<{line_id}>", "rule": "obvious", "why": "a reminder", "better": ""}
        return json.dumps({"flags": [flag, {"id": "nope", "rule": "obvious"}]})


def test_main_reports_the_judges_flags(tmp_path: Path, capsys: Any) -> None:
    judge = Judge()
    out = tmp_path / "flags.json"
    code = lines.main(["--content", str(_content(tmp_path)), "--json-out", str(out)], judge)
    assert code == 0
    flags = json.loads(out.read_text())
    assert [f["line"] for f in flags] == ["Ten minutes. Long enough to remember why."]
    assert "1 flagged of 3 lines" in capsys.readouterr().out
    assert len(judge.calls) == 1


def test_the_real_story_has_lines_to_review() -> None:
    groups = lines.collect()
    assert sum(len(g.lines) for g in groups) > 500


def test_accepted_lines_are_real_lines() -> None:
    accepted = json.loads(lines.ACCEPTED.read_text(encoding="utf-8"))
    assert all(isinstance(why, str) and why for why in accepted.values())


def test_since_leaves_out_the_lines_the_ref_already_held(capsys: Any) -> None:
    lines.main(["--dry-run"])
    everything = capsys.readouterr().out
    assert lines.main(["--dry-run", "--since", "HEAD"]) == 0
    assert capsys.readouterr().out != everything


def test_since_refuses_a_git_option(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_git(*_: Any, **__: Any) -> None:
        pytest.fail("git was run")

    monkeypatch.setattr(lines.subprocess, "run", no_git)
    with pytest.raises(SystemExit) as refused:
        lines.main(["--dry-run", "--since=--output=stolen"])
    assert refused.value.code == 2
