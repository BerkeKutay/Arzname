"""Gemini implementation of the LlmProvider interface (client.py).

Gemini has a free tier, so it is our first provider (notes/todo.md: lowest budget).
The free tier may use submitted content to improve Google's products, so we send only
public KAP document text here, never secrets or personal data.
"""

from collections.abc import Sequence
from typing import Any

import httpx
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from arzname.config import Settings
from arzname.llm.client import ProviderResponse, TransientProviderError

# A request that hangs must not block a whole batch. The SDK counts milliseconds.
REQUEST_TIMEOUT_MS = 120_000
_RATE_LIMITED = 429  # HTTP status "too many requests"


class EmptyAnswerError(TransientProviderError, ValueError):
    """Gemini sent no text (for example finish reason RECITATION). A new request may work."""


class GeminiProvider:
    name = "gemini"

    def __init__(self, client: Any) -> None:
        # `client` is a genai.Client. Tests pass a fake with the same `.models` shape.
        self._client = client

    def complete[T: BaseModel](
        self, prompt: str, schema: type[T], model: str, images: Sequence[bytes] = ()
    ) -> ProviderResponse[T]:
        # With images the request is: each page image first, then the instructions.
        contents: Any = prompt
        if images:
            contents = [types.Part.from_bytes(data=i, mime_type="image/png") for i in images]
            contents.append(prompt)
        try:
            response = self._client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=0,  # same answer every time: we copy, we do not create
                ),
            )
        except (errors.ServerError, httpx.TransportError) as error:  # incl. timeouts, dropped links
            raise TransientProviderError(f"Gemini temporary error: {error}") from error
        except errors.ClientError as error:
            if error.code == _RATE_LIMITED:
                raise TransientProviderError(f"Gemini rate limit: {error}") from error
            raise  # other 4xx errors (bad request, bad key) will not fix themselves
        if not response.text:
            raise EmptyAnswerError("Gemini returned an empty answer")
        usage = response.usage_metadata
        if usage is None:
            raise ValueError("Gemini returned no token counts, the cost log would be wrong")

        # We validate the JSON ourselves instead of trusting the SDK's own parsing.
        parsed = schema.model_validate_json(response.text)
        # "Thinking" tokens are billed as output tokens, so they count as output here.
        output_tokens = (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
        return ProviderResponse(
            parsed=parsed,
            input_tokens=usage.prompt_token_count or 0,
            output_tokens=output_tokens,
        )


def create_gemini_provider(settings: Settings) -> GeminiProvider:
    if settings.gemini_api_key is None:
        raise ValueError("GEMINI_API_KEY is not set (put it in .env)")
    client = genai.Client(
        api_key=settings.gemini_api_key.get_secret_value(),
        http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
    )
    return GeminiProvider(client)
