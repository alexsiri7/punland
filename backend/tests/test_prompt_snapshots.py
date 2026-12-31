"""What each Act 1 character is told before, during and after its goal (#527), and a character with
deals in each state of theirs (#547)."""

import pytest
from prompt_snapshots import SNAPSHOTS, STATES, render


@pytest.mark.parametrize("state", STATES)
def test_the_character_is_told_what_its_snapshot_says(state: str) -> None:
    told = (SNAPSHOTS / f"{state}.txt").read_text(encoding="utf-8")
    assert render(state) == told, (
        "the prompt changed: run `python tests/prompt_snapshots.py` and review the diff"
    )
