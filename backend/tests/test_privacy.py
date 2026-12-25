"""The published privacy policy names who the models come from and how long play data is kept."""

from pathlib import Path

import pytest

from punland_api import config, telemetry

POLICY = Path(__file__).parents[2] / "frontend" / "public" / "privacy.html"
# A model id's provider prefix, as the policy names it to players.
PROVIDERS = {"mistral": "Mistral", "xai": "xAI", "anthropic": "Anthropic"}


@pytest.mark.parametrize("model", [config.DEFAULT_DIALOGUE_MODEL, config.DEFAULT_CAT_OPTIONS_MODEL])
def test_the_policy_names_each_default_models_provider(model: str) -> None:
    assert PROVIDERS[model.split("/")[0]] in POLICY.read_text(encoding="utf-8")


def test_the_policy_states_how_long_play_data_is_kept() -> None:
    assert f"{telemetry.RETAIN_DAYS} days" in POLICY.read_text(encoding="utf-8")
