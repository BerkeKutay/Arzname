"""The one entry point for talking to an LLM: complete_structured.

CLAUDE.md section 5: switching provider (Claude, Gemini, a fake for tests) is only
configuration. This module knows nothing about any real provider; it works with
anything that follows the LlmProvider interface.
"""

import time
from collections.abc import Callable, Mapping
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


class LlmProvider(Protocol):
    name: str  # goes into the cost log, e.g. "gemini"

    def complete[T: BaseModel](
        self, prompt: str, schema: type[T], model: str
    ) -> ProviderResponse[T]:
        """Send the prompt and return an answer that fits `schema`."""
        ...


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
    clock: Callable[[], float] = time.monotonic,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> T:
    """Fill the prompt, call the provider, log the call, return the parsed answer.

    A call that fails is not logged: a failed request normally has no answer to count.
    """
    text = render(prompt.text, values)  # raises before any request if a value is missing

    started = clock()
    response = provider.complete(text, schema, model)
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
