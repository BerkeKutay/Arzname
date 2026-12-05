"""The one entry point for talking to an LLM: complete_structured.

CLAUDE.md section 5: switching provider (Claude, Gemini, a fake for tests) is only
configuration. This module knows nothing about any real provider; it works with
anything that follows the LlmProvider interface.
"""

import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from arzname.llm.log import CallRecord, ModelPrice, append_call, estimate_cost
from arzname.llm.prompts import Prompt, render


@dataclass(frozen=True)
class ProviderResponse[T: BaseModel]:
    parsed: T  # the answer, already checked against the schema
    input_tokens: int
    output_tokens: int


class TransientProviderError(Exception):
    """A temporary problem (busy server, rate limit, timeout): trying again may work."""


class LlmProvider(Protocol):
    name: str  # goes into the cost log, e.g. "gemini"

    def complete[T: BaseModel](
        self, prompt: str, schema: type[T], model: str, images: Sequence[bytes] = ()
    ) -> ProviderResponse[T]:
        """Send the prompt (and optional PNG page images); return an answer fitting `schema`."""
        ...


class RetryingProvider:
    """Wraps any provider and retries it when it raises TransientProviderError.

    The wait doubles each time (2 s, 4 s, ...). Other errors are not retried, because
    asking again would give the same error (a bad request) or cost money for nothing.
    """

    def __init__(
        self,
        inner: LlmProvider,
        max_attempts: int = 3,
        base_delay: float = 2.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self._inner = inner
        self._max_attempts = max_attempts
        self._base_delay = base_delay
        self._sleep = sleep
        self.name = inner.name

    def complete[T: BaseModel](
        self, prompt: str, schema: type[T], model: str, images: Sequence[bytes] = ()
    ) -> ProviderResponse[T]:
        for attempt in range(1, self._max_attempts + 1):
            try:
                return self._inner.complete(prompt, schema, model, images)
            except TransientProviderError:
                if attempt == self._max_attempts:
                    raise
                self._sleep(self._base_delay * 2 ** (attempt - 1))
        raise AssertionError("unreachable")  # the loop always returns or raises


def complete_structured[T: BaseModel](
    *,
    provider: LlmProvider,
    model: str,
    prompt: Prompt,
    values: Mapping[str, str],
    schema: type[T],
    log_path: Path,
    prices: Mapping[str, ModelPrice],
    document_id: str | None = None,
    images: Sequence[bytes] = (),
    clock: Callable[[], float] = time.monotonic,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> T:
    """Fill the prompt, call the provider, log the call, return the parsed answer.

    A call that fails is not logged: a failed request normally has no answer to count.
    """
    text = render(prompt.text, values)  # raises before any request if a value is missing

    started = clock()
    response = provider.complete(text, schema, model, images)
    duration = clock() - started

    append_call(
        CallRecord(
            timestamp=now(),
            provider=provider.name,
            model=model,
            prompt_file=prompt.file_name,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            cost_usd=estimate_cost(
                model, response.input_tokens, response.output_tokens, dict(prices)
            ),
            duration_seconds=duration,
            document_id=document_id,
        ),
        log_path,
    )
    return response.parsed
