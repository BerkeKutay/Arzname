from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from arzname.extract.fon import extract_plan_page, extract_usage_page
from arzname.llm.client import ProviderResponse
from arzname.llm.log import read_calls
from tests.test_fon_checks import PAGE3, PAGE4, PLAN, USAGE

DOC = "4028328d9b5e6824019b74438c297664"
PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


class FakeProvider:
    name = "fake"

    def __init__(self, answer: BaseModel) -> None:
        self.answer = answer
        self.prompts: list[str] = []

    def complete[T: BaseModel](
        self, prompt: str, schema: type[T], model: str, images: Sequence[bytes] = ()
    ) -> ProviderResponse[T]:
        self.prompts.append(prompt)
        parsed = schema.model_validate(self.answer.model_dump())
        return ProviderResponse(parsed=parsed, input_tokens=10, output_tokens=5)


def common(tmp_path: Path) -> dict[str, object]:
    return {
        "model": "m",
        "belge_id": DOC,
        "log_path": tmp_path / "log.jsonl",
        "prices": {},
        "prompts_dir": PROMPTS_DIR,
        "now": lambda: datetime(2026, 12, 5, tzinfo=UTC),
    }


def test_plan_page_gives_plans_income_and_no_problems(tmp_path: Path) -> None:
    result = extract_plan_page(
        provider=FakeProvider(PLAN),
        page_text=PAGE3,
        sayfa=3,
        **common(tmp_path),  # type: ignore[arg-type]
    )
    assert len(result.plans) == 3
    assert result.income is not None
    assert result.problems == []


def test_usage_page_is_checked_against_the_income(tmp_path: Path) -> None:
    plan = extract_plan_page(
        provider=FakeProvider(PLAN),
        page_text=PAGE3,
        sayfa=3,
        **common(tmp_path),  # type: ignore[arg-type]
    )
    result = extract_usage_page(
        provider=FakeProvider(USAGE),
        page_text=PAGE4,
        sayfa=4,
        income=plan.income,
        **common(tmp_path),  # type: ignore[arg-type]
    )
    assert len(result.rows) == 3
    assert result.total is not None
    assert result.problems == []


def test_both_calls_are_logged_with_their_prompt_files(tmp_path: Path) -> None:
    extract_plan_page(
        provider=FakeProvider(PLAN),
        page_text=PAGE3,
        sayfa=3,
        **common(tmp_path),  # type: ignore[arg-type]
    )
    extract_usage_page(
        provider=FakeProvider(USAGE),
        page_text=PAGE4,
        sayfa=4,
        **common(tmp_path),  # type: ignore[arg-type]
    )
    files = [r.prompt_file for r in read_calls(tmp_path / "log.jsonl")]
    assert files == ["fon_plan.v2.md", "fon_kullanim.v3.md"]


# --- income on a page of its own (held-out ALBTN, CITAS) -------------------------------


def test_income_can_be_read_from_another_page(tmp_path: Path) -> None:
    from arzname.extract.fon import extract_income_page

    result = extract_income_page(
        provider=FakeProvider(PLAN),  # the answer also holds plan rows: they are ignored
        page_text=PAGE3,
        sayfa=3,
        **common(tmp_path),  # type: ignore[arg-type]
    )
    assert result.income is not None
    assert result.income.net.kaynak.sayfa == 3
    assert result.problems == []


def test_a_page_without_the_income_is_reported_not_guessed(tmp_path: Path) -> None:
    from arzname.extract.fon import extract_income_page
    from arzname.schemas.cikti import PlanSayfasiCikti

    nothing = PlanSayfasiCikti(plan_satirlari=[], gelir=None)
    result = extract_income_page(
        provider=FakeProvider(nothing),
        page_text="no amounts here",
        sayfa=2,
        **common(tmp_path),  # type: ignore[arg-type]
    )
    assert result.income is None
    assert [p.code for p in result.problems] == ["income_not_found"]
