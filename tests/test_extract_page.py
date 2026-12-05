from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel

from arzname.extract.gerceklesme import extract_page
from arzname.llm.client import ProviderResponse
from arzname.llm.log import ModelPrice, read_calls
from arzname.schemas.cikti import TabloCikti

PAGE_TEXT = (Path(__file__).parent / "fixtures" / "realization_table_page.txt").read_text(
    encoding="utf-8"
)
PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
DOC = "4028328c9e276fa9019e602ca66236c1"
PRICES = {"m": ModelPrice(input_per_million=Decimal("0"), output_per_million=Decimal("0"))}


def table_dict(
    quote: str = "Net Satışlar 125.438 31.360 31.767 101%", actual: str = "31.767"
) -> dict:
    return {
        "olcek_birim_metni": "Bin EUR",
        "kosul": "TMS 29 etkisi hariç",
        "donem": "01.01.2026-31.03.2026",
        "satirlar": [
            {
                "kalem": "Net Satışlar",
                "tahmin": "31.360",
                "gerceklesen": actual,
                "oran": "101%",
                "alinti": quote,
            }
        ],
    }


class FakeProvider:
    name = "fake"

    def __init__(self, answer: dict) -> None:
        self.answer = answer
        self.prompts: list[str] = []

    def complete[T: BaseModel](
        self, prompt: str, schema: type[T], model: str, images: Sequence[bytes] = ()
    ) -> ProviderResponse[T]:
        self.prompts.append(prompt)
        return ProviderResponse(
            parsed=schema.model_validate(self.answer), input_tokens=100, output_tokens=20
        )


def run(provider: FakeProvider, tmp_path: Path):  # noqa: ANN202
    return extract_page(
        provider=provider,
        model="m",
        page_text=PAGE_TEXT,
        belge_id=DOC,
        sayfa=6,
        log_path=tmp_path / "log.jsonl",
        prices=PRICES,
        prompts_dir=PROMPTS_DIR,
        now=lambda: datetime(2026, 12, 5, tzinfo=UTC),
    )


def test_extracts_rows_with_sources_and_no_problems(tmp_path: Path) -> None:
    result = run(FakeProvider(table_dict()), tmp_path)
    [row] = result.rows
    assert row.tahmin.deger == Decimal("31360")
    assert row.tahmin.kaynak.sayfa == 6
    assert result.problems == []


def test_the_page_text_is_sent_inside_the_prompt(tmp_path: Path) -> None:
    provider = FakeProvider(table_dict())
    run(provider, tmp_path)
    assert "Net Satışlar" in provider.prompts[0]
    assert "{{page_text}}" not in provider.prompts[0]


def test_the_call_is_logged_with_prompt_version_and_document(tmp_path: Path) -> None:
    run(FakeProvider(table_dict()), tmp_path)
    [record] = read_calls(tmp_path / "log.jsonl")
    assert record.prompt_file == "gerceklesme.v4.md"
    assert record.document_id == DOC


def test_a_copied_wrong_number_is_reported_not_hidden(tmp_path: Path) -> None:
    # The LLM "read" 31.768, but the page says 31.767 (and the quote has 31.767).
    result = run(FakeProvider(table_dict(actual="31.768")), tmp_path)
    assert len(result.rows) == 1  # we keep the row: the caller decides what to do
    assert "number_not_in_quote" in {p.code for p in result.problems}


def test_an_invented_quote_is_reported(tmp_path: Path) -> None:
    result = run(FakeProvider(table_dict(quote="Net Satışlar 1 31.360 31.767 101%")), tmp_path)
    assert "quote_not_on_page" in {p.code for p in result.problems}


def test_answer_type_is_the_table_model() -> None:
    assert TabloCikti.model_validate(table_dict()).satirlar[0].kalem == "Net Satışlar"
