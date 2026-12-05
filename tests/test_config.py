import pytest
from pydantic import ValidationError

from arzname.config import Settings


def test_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.llm_provider == "anthropic"
    assert settings.anthropic_api_key is None


def test_invalid_provider_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "antropic")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]
