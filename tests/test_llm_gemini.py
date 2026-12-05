from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from google.genai import errors
from pydantic import BaseModel, SecretStr, ValidationError

from arzname.config import Settings
from arzname.llm.client import TransientProviderError
from arzname.llm.gemini import REQUEST_TIMEOUT_MS, GeminiProvider, create_gemini_provider


class Answer(BaseModel):
    total: int


class FakeModels:
    def __init__(self, text: str | None, usage: object | None) -> None:
        self.text = text
        self.usage = usage
        self.requests: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> SimpleNamespace:
        self.requests.append(kwargs)
        return SimpleNamespace(text=self.text, usage_metadata=self.usage)


def make_provider(
    text: str | None, usage: object | None = "default"
) -> tuple[GeminiProvider, FakeModels]:
    if usage == "default":
        usage = SimpleNamespace(
            prompt_token_count=1000, candidates_token_count=200, thoughts_token_count=50
        )
    models = FakeModels(text, usage)
    return GeminiProvider(SimpleNamespace(models=models)), models


def test_provider_name_is_gemini() -> None:
    assert make_provider("{}")[0].name == "gemini"


def test_returns_the_parsed_answer_and_the_token_counts() -> None:
    provider, _ = make_provider('{"total": 42}')
    response = provider.complete("read this", Answer, "some-model")
    assert response.parsed == Answer(total=42)
    assert response.input_tokens == 1000


def test_thinking_tokens_count_as_output_tokens() -> None:
    provider, _ = make_provider('{"total": 1}')
    assert provider.complete("p", Answer, "m").output_tokens == 250  # 200 + 50


def test_missing_thinking_count_is_treated_as_zero() -> None:
    usage = SimpleNamespace(
        prompt_token_count=10, candidates_token_count=5, thoughts_token_count=None
    )
    provider, _ = make_provider('{"total": 1}', usage)
    assert provider.complete("p", Answer, "m").output_tokens == 5


def test_request_asks_for_json_that_fits_the_schema_without_randomness() -> None:
    provider, models = make_provider('{"total": 1}')
    provider.complete("read this", Answer, "some-model")
    [request] = models.requests
    assert request["model"] == "some-model"
    assert request["contents"] == "read this"
    config = request["config"]
    assert config.response_mime_type == "application/json"
    assert config.response_schema is Answer
    assert config.temperature == 0


def test_answer_that_does_not_fit_the_schema_raises() -> None:
    provider, _ = make_provider('{"total": "not a number"}')
    with pytest.raises(ValidationError):
        provider.complete("p", Answer, "m")


@pytest.mark.parametrize("text", [None, ""])
def test_empty_answer_raises(text: str | None) -> None:
    provider, _ = make_provider(text)
    with pytest.raises(ValueError):
        provider.complete("p", Answer, "m")


def test_missing_usage_information_raises() -> None:
    # Without token counts the cost log would be wrong, so we refuse to continue.
    provider, _ = make_provider('{"total": 1}', usage=None)
    with pytest.raises(ValueError):
        provider.complete("p", Answer, "m")


def test_create_provider_needs_an_api_key() -> None:
    settings = Settings(_env_file=None, gemini_api_key=None)  # type: ignore[call-arg]
    with pytest.raises(ValueError):
        create_gemini_provider(settings)


def test_create_provider_with_a_key() -> None:
    settings = Settings(_env_file=None, gemini_api_key=SecretStr("fake-key"))  # type: ignore[call-arg]
    assert create_gemini_provider(settings).name == "gemini"


def test_created_client_has_a_request_timeout() -> None:
    settings = Settings(_env_file=None, gemini_api_key=SecretStr("fake-key"))  # type: ignore[call-arg]
    provider = create_gemini_provider(settings)
    timeout_ms = provider._client._api_client._http_options.timeout  # noqa: SLF001
    assert timeout_ms == REQUEST_TIMEOUT_MS


# --- temporary errors become TransientProviderError, others stay as they are -------------


class RaisingModels:
    def __init__(self, error: Exception) -> None:
        self.error = error

    def generate_content(self, **kwargs: Any) -> None:
        raise self.error


def provider_raising(error: Exception) -> GeminiProvider:
    return GeminiProvider(SimpleNamespace(models=RaisingModels(error)))


def api_error(cls: type[errors.APIError], code: int) -> errors.APIError:
    return cls(code, {"error": {"message": "x", "status": "X"}}, None)


@pytest.mark.parametrize(
    "error",
    [
        api_error(errors.ServerError, 503),
        api_error(errors.ServerError, 500),
        api_error(errors.ClientError, 429),
        httpx.ReadTimeout("slow"),
    ],
)
def test_temporary_problems_are_marked_as_transient(error: Exception) -> None:
    with pytest.raises(TransientProviderError):
        provider_raising(error).complete("p", Answer, "m")


@pytest.mark.parametrize(
    "error", [api_error(errors.ClientError, 400), api_error(errors.ClientError, 403)]
)
def test_other_client_errors_are_not_transient(error: errors.APIError) -> None:
    with pytest.raises(errors.ClientError):
        provider_raising(error).complete("p", Answer, "m")


def test_images_are_sent_as_png_parts_before_the_prompt() -> None:
    provider, models = make_provider('{"total": 1}')
    provider.complete("read this", Answer, "m", images=[b"\x89PNG-1", b"\x89PNG-2"])
    contents = models.requests[0]["contents"]
    assert len(contents) == 3
    assert contents[0].inline_data.data == b"\x89PNG-1"
    assert contents[0].inline_data.mime_type == "image/png"
    assert contents[1].inline_data.data == b"\x89PNG-2"
    assert contents[2] == "read this"
