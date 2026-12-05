from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from arzname.llm.log import CallRecord, ModelPrice, append_call, estimate_cost, read_calls

PRICES = {
    "cheap-model": ModelPrice(input_per_million=Decimal("1"), output_per_million=Decimal("5"))
}


def make_record(**changes: object) -> CallRecord:
    data: dict[str, object] = {
        "timestamp": datetime(2026, 12, 5, 10, 30, tzinfo=UTC),
        "provider": "fake",
        "model": "cheap-model",
        "prompt_file": "gerceklesme.v1.md",
        "input_tokens": 1200,
        "output_tokens": 300,
        "cost_usd": Decimal("0.0027"),
        "duration_seconds": 1.5,
        "document_id": "4028328c9e276fa9019e602ca66236c1",
    }
    data.update(changes)
    return CallRecord(**data)  # type: ignore[arg-type]


# --- estimate_cost -------------------------------------------------------------------


def test_cost_is_tokens_times_price_per_million() -> None:
    # 1M input tokens * $1 + 500k output tokens * $5 per million = 1 + 2.5
    assert estimate_cost("cheap-model", 1_000_000, 500_000, PRICES) == Decimal("3.5")


def test_cost_of_zero_tokens_is_zero() -> None:
    assert estimate_cost("cheap-model", 0, 0, PRICES) == Decimal("0")


def test_unknown_model_gives_no_cost_instead_of_a_guess() -> None:
    assert estimate_cost("mystery-model", 1000, 1000, PRICES) is None


# --- CallRecord ----------------------------------------------------------------------


def test_record_rejects_negative_tokens() -> None:
    with pytest.raises(ValidationError):
        make_record(input_tokens=-1)


def test_record_needs_a_timezone_aware_timestamp() -> None:
    with pytest.raises(ValidationError):
        make_record(timestamp=datetime(2026, 12, 5, 10, 30))  # no timezone


def test_cost_and_document_id_may_be_unknown() -> None:
    record = make_record(cost_usd=None, document_id=None)
    assert record.cost_usd is None
    assert record.document_id is None


# --- append_call / read_calls --------------------------------------------------------


def test_append_creates_the_file_and_the_parent_folders(tmp_path: Path) -> None:
    path = tmp_path / "data" / "llm_calls.jsonl"
    append_call(make_record(), path)
    assert path.exists()


def test_each_call_is_one_line(tmp_path: Path) -> None:
    path = tmp_path / "llm_calls.jsonl"
    append_call(make_record(), path)
    append_call(make_record(model="other"), path)
    assert len(path.read_text(encoding="utf-8").splitlines()) == 2


def test_records_survive_a_roundtrip_with_exact_decimals(tmp_path: Path) -> None:
    path = tmp_path / "llm_calls.jsonl"
    first = make_record()
    second = make_record(cost_usd=None, document_id=None, model="other")
    append_call(first, path)
    append_call(second, path)
    assert read_calls(path) == [first, second]


def test_reading_a_missing_file_gives_an_empty_list(tmp_path: Path) -> None:
    assert read_calls(tmp_path / "nope.jsonl") == []
