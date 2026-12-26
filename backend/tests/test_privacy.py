"""The published privacy policy names who the models come from and how long play data and feedback are kept."""

import re
from pathlib import Path

import pytest

from punland_api import config, telemetry

POLICY = Path(__file__).parents[2] / "frontend" / "public" / "privacy.html"
# A model id's provider prefix, as the policy names it to players.
PROVIDERS = {"mistral": "Mistral", "xai": "xAI", "anthropic": "Anthropic"}


def stated(pattern: str) -> list[str]:
    """What the policy says at the pattern's group, wherever the statement is made."""
    text = " ".join(POLICY.read_text(encoding="utf-8").split())
    return re.findall(pattern, text, re.IGNORECASE)


@pytest.mark.parametrize(
    ("model", "role"),
    [
        (config.DEFAULT_DIALOGUE_MODEL, "the characters' replies"),
        (config.DEFAULT_CAT_OPTIONS_MODEL, "the replies suggested to you"),
    ],
)
def test_the_policy_names_each_default_models_provider(model: str, role: str) -> None:
    provider = PROVIDERS[model.split("/")[0]]
    assert stated(rf"(\w+) \({role}\)") == [provider]
    [handlers] = stated(r"<strong>(Requesty[^<]*)</strong>")
    assert provider in handlers


def test_the_policy_states_how_long_play_data_is_kept() -> None:
    # Said twice: under "Play data" and under "How long we keep it".
    assert stated(r"play data (?:is deleted )?after (\d+) days") == [str(telemetry.RETAIN_DAYS)] * 2


def test_the_policy_states_how_long_feedback_is_kept() -> None:
    assert stated(r"feedback after (\d+) days") == [str(telemetry.FEEDBACK_RETAIN_DAYS)]
