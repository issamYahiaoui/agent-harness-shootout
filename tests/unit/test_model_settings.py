import pytest
from pydantic import ValidationError

from shootout.adapters.models.openai_compatible import OpenAICompatibleModelSource, Pricing
from shootout.adapters.models.scripted import ScriptedModelSource
from shootout.settings import Settings
from shootout.wiring import model_source


def test_scripted_fake_is_the_default() -> None:
    assert isinstance(model_source(Settings(_env_file=None)), ScriptedModelSource)  # pyright: ignore[reportCallIssue]


def test_openai_compatible_needs_a_base_url_and_a_model_name() -> None:
    with pytest.raises(ValidationError, match="SHOOTOUT_MODEL_BASE_URL"):
        Settings(model="openai-compatible", model_name="gpt-5-mini")


def test_openai_compatible_builds_the_provider_source() -> None:
    settings = Settings(
        model="openai-compatible", model_base_url="http://localhost:11434/v1", model_name="llama3.2"
    )
    source = model_source(settings)
    assert isinstance(source, OpenAICompatibleModelSource)
    assert source.name == "llama3.2"


def test_the_key_is_kept_out_of_reprs() -> None:
    settings = Settings(
        model="openai-compatible",
        model_base_url="https://api.example.com/v1",
        model_name="m",
        model_api_key="sk-secret",  # pyright: ignore[reportArgumentType]
    )
    assert "sk-secret" not in repr(settings)


def test_pricing_is_per_million_tokens() -> None:
    assert Pricing(1.0, 4.0).cost(1_000_000, 500_000) == pytest.approx(3.0)
    assert Pricing().cost(10, 10) == 0.0
