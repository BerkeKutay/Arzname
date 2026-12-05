from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import BaseModel

from arzname.llm.client import ProviderResponse, complete_structured
from arzname.llm.log import ModelPrice, read_calls
from arzname.llm.prompts import Prompt

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
PRICES = {
    "cheap-model": ModelPrice(input_per_million=Decimal("1"), output_per_million=Decimal("5"))
}
PROMPT = Prompt(file_name="demo.v1.md", text="Read this: {{page_text}}")


class Answer(BaseModel):
    total: int


class FakeProvider:
    """Stands in for a real LLM: no network, no cost. Remembers what it was asked."""

    name = "fake"

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[tuple[str, type[BaseModel], str]] = []
        self.images: list[tuple[bytes, ...]] = []

    def complete[T: BaseModel](
        self, prompt: str, schema: type[T], model: str, images: Sequence[bytes] = ()
    ) -> ProviderResponse[T]:
        self.calls.append((prompt, schema, model))
        self.images.append(tuple(images))
        if self.fail:
            raise RuntimeError("provider is down")
        return ProviderResponse(
            parsed=schema.model_validate({"total": 42}),
            input_tokens=1_000_000,
            output_tokens=500_000,
        )


def run(provider: FakeProvider, log_path: Path, **changes: object) -> Answer:
    clock_values = iter([10.0, 12.5])  # start and end of the call: 2.5 seconds
    arguments: dict[str, object] = {
        "provider": provider,
        "model": "cheap-model",
        "prompt": PROMPT,
        "values": {"page_text": "Net Satışlar 31.767"},
        "schema": Answer,
        "log_path": log_path,
        "prices": PRICES,
        "document_id": "doc1",
        "clock": lambda: next(clock_values),
        "now": lambda: NOW,
    }
    arguments.update(changes)
    return complete_structured(**arguments)  # type: ignore[arg-type]


def test_returns_the_parsed_answer(tmp_path: Path) -> None:
    assert run(FakeProvider(), tmp_path / "log.jsonl") == Answer(total=42)


def test_provider_gets_the_rendered_prompt_the_model_and_the_schema(tmp_path: Path) -> None:
    provider = FakeProvider()
    run(provider, tmp_path / "log.jsonl")
    assert provider.calls == [("Read this: Net Satışlar 31.767", Answer, "cheap-model")]


def test_the_call_is_written_to_the_log(tmp_path: Path) -> None:
    log = tmp_path / "log.jsonl"
    run(FakeProvider(), log)
    [record] = read_calls(log)
    assert record.provider == "fake"
    assert record.model == "cheap-model"
    assert record.prompt_file == "demo.v1.md"
    assert record.input_tokens == 1_000_000
    assert record.output_tokens == 500_000
    assert record.cost_usd == Decimal("3.5")  # 1M * $1 + 0.5M * $5, per million
    assert record.duration_seconds == 2.5
    assert record.document_id == "doc1"
    assert record.timestamp == NOW


def test_unknown_model_price_is_logged_as_no_cost(tmp_path: Path) -> None:
    log = tmp_path / "log.jsonl"
    run(FakeProvider(), log, prices={})
    assert read_calls(log)[0].cost_usd is None


def test_missing_prompt_value_stops_before_any_call_is_made(tmp_path: Path) -> None:
    provider = FakeProvider()
    log = tmp_path / "log.jsonl"
    with pytest.raises(ValueError):
        run(provider, log, values={})
    assert provider.calls == []  # no request, so no money spent
    assert read_calls(log) == []


def test_provider_error_is_raised_and_nothing_is_logged(tmp_path: Path) -> None:
    log = tmp_path / "log.jsonl"
    with pytest.raises(RuntimeError):
        run(FakeProvider(fail=True), log)
    assert read_calls(log) == []


def test_images_are_passed_to_the_provider(tmp_path: Path) -> None:
    provider = FakeProvider()
    run(provider, tmp_path / "log.jsonl", images=[b"page-1", b"page-2"])
    assert provider.images == [(b"page-1", b"page-2")]


def test_no_images_by_default(tmp_path: Path) -> None:
    provider = FakeProvider()
    run(provider, tmp_path / "log.jsonl")
    assert provider.images == [()]
