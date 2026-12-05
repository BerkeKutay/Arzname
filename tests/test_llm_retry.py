from collections.abc import Sequence

import pytest
from pydantic import BaseModel

from arzname.llm.client import ProviderResponse, RetryingProvider, TransientProviderError


class Answer(BaseModel):
    total: int


class FlakyProvider:
    """Fails with the given errors first, then answers."""

    name = "flaky"

    def __init__(self, errors: Sequence[Exception]) -> None:
        self.errors = list(errors)
        self.calls = 0
        self.images: list[tuple[bytes, ...]] = []

    def complete[T: BaseModel](
        self, prompt: str, schema: type[T], model: str, images: Sequence[bytes] = ()
    ) -> ProviderResponse[T]:
        self.calls += 1
        self.images.append(tuple(images))
        if self.errors:
            raise self.errors.pop(0)
        return ProviderResponse(
            parsed=schema.model_validate({"total": 1}), input_tokens=1, output_tokens=1
        )


def make(
    errors: Sequence[Exception], attempts: int = 3
) -> tuple[RetryingProvider, FlakyProvider, list[float]]:
    inner = FlakyProvider(errors)
    sleeps: list[float] = []
    return (
        RetryingProvider(inner, max_attempts=attempts, base_delay=2.0, sleep=sleeps.append),
        inner,
        sleeps,
    )


def test_it_has_the_name_of_the_wrapped_provider() -> None:
    assert make([])[0].name == "flaky"


def test_success_on_the_first_try_does_not_wait() -> None:
    provider, inner, sleeps = make([])
    assert provider.complete("p", Answer, "m").parsed == Answer(total=1)
    assert inner.calls == 1
    assert sleeps == []


def test_temporary_errors_are_retried_with_growing_waits() -> None:
    provider, inner, sleeps = make([TransientProviderError("503"), TransientProviderError("503")])
    assert provider.complete("p", Answer, "m").parsed == Answer(total=1)
    assert inner.calls == 3
    assert sleeps == [2.0, 4.0]


def test_gives_up_after_the_last_attempt_and_raises_the_error() -> None:
    errors = [TransientProviderError("a"), TransientProviderError("b"), TransientProviderError("c")]
    provider, inner, sleeps = make(errors, attempts=3)
    with pytest.raises(TransientProviderError, match="c"):
        provider.complete("p", Answer, "m")
    assert inner.calls == 3
    assert sleeps == [2.0, 4.0]  # no wait after the last failure


def test_other_errors_are_not_retried() -> None:
    provider, inner, sleeps = make([ValueError("bad request")])
    with pytest.raises(ValueError):
        provider.complete("p", Answer, "m")
    assert inner.calls == 1
    assert sleeps == []


def test_at_least_one_attempt_is_required() -> None:
    with pytest.raises(ValueError):
        make([], attempts=0)


def test_images_are_forwarded_on_every_attempt() -> None:
    provider, inner, _ = make([TransientProviderError("503")])
    provider.complete("p", Answer, "m", images=[b"img"])
    assert inner.images == [(b"img",), (b"img",)]
