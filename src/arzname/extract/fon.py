"""Turn what the LLM read from a fund usage report into validated fund models.

Same idea as extract/gerceklesme.py: the LLM only copies text, and Python parses
numbers, reads ranges, splits units and adds the source.
"""

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel

from arzname.extract.gerceklesme import split_scale_and_unit
from arzname.llm.client import LlmProvider, complete_structured
from arzname.llm.log import ModelPrice
from arzname.llm.prompts import load_prompt
from arzname.schemas import Deger, FonGeliri, FonKullanimDurumu, FonKullanimPlani, Kaynak
from arzname.schemas.cikti import (
    DegerCikti,
    GelirCikti,
    KullanimSatiriCikti,
    KullanimSayfasiCikti,
    PlanSayfasiCikti,
)
from arzname.utils.numbers import parse_tr_number
from arzname.validate.checks import Problem
from arzname.validate.fon_checks import plan_page_problems, usage_page_problems

_NUMBER = r"\d+(?:,\d+)?"
# "%50 - 60", "%20-25", "% 20 - %25", "%100", "%22,5": one number or a range of two.
_PERCENT_RANGE = re.compile(rf"%?\s*({_NUMBER})\s*(?:-\s*%?\s*({_NUMBER}))?", re.ASCII)


def parse_percent_range(text: str) -> tuple[Decimal, Decimal | None]:
    """Read "%50 - 60" as (50, 60) and "%100" as (100, None)."""
    cleaned = text.strip().strip("()").replace("–", "-").replace("—", "-")
    match = _PERCENT_RANGE.fullmatch(cleaned)
    if match is None:
        raise ValueError(f"Not a percentage or a range: {text!r}")
    low, high = match.groups()
    return parse_tr_number(low), parse_tr_number(high) if high is not None else None


def _percent(number: Decimal, kaynak: Kaynak) -> Deger:
    return Deger(deger=number, birim="%", kaynak=kaynak)


def _amount(cell: str, unit_text: str, kaynak: Kaynak) -> Deger:
    scale, unit = split_scale_and_unit(unit_text.strip("() "))
    return Deger(deger=parse_tr_number(cell), olcek=scale, birim=unit, kaynak=kaynak)


def build_plan_rows(page: PlanSayfasiCikti, belge_id: str, sayfa: int) -> list[FonKullanimPlani]:
    rows = []
    for item in page.plan_satirlari:
        kaynak = Kaynak(belge_id=belge_id, sayfa=sayfa, alinti=item.alinti)
        low, high = parse_percent_range(item.oran)
        rows.append(
            FonKullanimPlani(
                amac=item.amac,
                oran_alt=_percent(low, kaynak),
                oran_ust=_percent(high, kaynak) if high is not None else None,
            )
        )
    return rows


def build_income(gelir: GelirCikti, belge_id: str, sayfa: int) -> FonGeliri:
    def make(item: DegerCikti) -> Deger:
        kaynak = Kaynak(belge_id=belge_id, sayfa=sayfa, alinti=item.alinti)
        return _amount(item.metin, gelir.birim_metni, kaynak)

    return FonGeliri(
        brut=make(gelir.brut) if gelir.brut else None,
        tahmini_masraf=make(gelir.tahmini_masraf) if gelir.tahmini_masraf else None,
        gerceklesen_masraf=make(gelir.gerceklesen_masraf) if gelir.gerceklesen_masraf else None,
        net=make(gelir.net),
    )


_AMOUNT_RANGE = re.compile(r"\s*(\d[\d.,]*)\s*[-–—]\s*(\d[\d.,]*)\s*")


def _split_amount_range(cell: str) -> tuple[str, str] | None:
    """ "121.449.900-182.174.850" gives its two ends; a single amount gives None."""
    match = _AMOUNT_RANGE.fullmatch(cell)
    return (match.group(1), match.group(2)) if match else None


def _usage_row(
    item: KullanimSatiriCikti, unit_text: str, belge_id: str, sayfa: int
) -> FonKullanimDurumu:
    kaynak = Kaynak(belge_id=belge_id, sayfa=sayfa, alinti=item.alinti)
    share = None
    if item.pay is not None and item.pay.strip():
        low, high = parse_percent_range(item.pay)
        if high is None:  # a share range is the plan's job (the plan page has it)
            share = _percent(low, kaynak)
    planned: dict[str, Deger] = {}
    if (ends := _split_amount_range(item.toplam)) is not None:
        planned = {
            "toplam_alt": _amount(ends[0], unit_text, kaynak),
            "toplam_ust": _amount(ends[1], unit_text, kaynak),
        }
    else:
        planned = {"toplam": _amount(item.toplam, unit_text, kaynak)}
    remaining = None
    if item.kalan and item.kalan.strip() and _split_amount_range(item.kalan) is None:
        remaining = _amount(item.kalan, unit_text, kaynak)
    return FonKullanimDurumu(
        amac=item.amac,
        pay=share,
        kullanilan=_amount(item.kullanilan, unit_text, kaynak),
        kalan=remaining,
        **planned,
    )


def build_usage_rows(
    page: KullanimSayfasiCikti, belge_id: str, sayfa: int
) -> tuple[list[FonKullanimDurumu], FonKullanimDurumu | None]:
    """Return the purpose rows and, separately, the total row (None if the page has none)."""
    rows = [_usage_row(item, page.birim_metni, belge_id, sayfa) for item in page.satirlar]
    total = None
    if page.toplam_satiri is not None:
        total = _usage_row(page.toplam_satiri, page.birim_metni, belge_id, sayfa)
    return rows, total


@dataclass(frozen=True)
class PlanExtraction:
    plans: list[FonKullanimPlani]
    income: FonGeliri | None
    problems: list[Problem]  # empty means every automatic check passed


@dataclass(frozen=True)
class UsageExtraction:
    rows: list[FonKullanimDurumu]
    total: FonKullanimDurumu | None
    problems: list[Problem]


def _ask[T: BaseModel](
    *,
    prompt_name: str,
    schema: type[T],
    provider: LlmProvider,
    model: str,
    page_text: str,
    belge_id: str,
    log_path: Path,
    prices: Mapping[str, ModelPrice],
    prompt_version: int,
    prompts_dir: Path,
    now: Callable[[], datetime],
    images: Sequence[bytes] = (),
) -> T:
    prompt = load_prompt(prompt_name, prompt_version, prompts_dir)
    return complete_structured(
        provider=provider,
        model=model,
        prompt=prompt,
        values={"page_text": page_text},
        schema=schema,
        log_path=log_path,
        prices=prices,
        document_id=belge_id,
        images=images,
        now=now,
    )


def extract_plan_page(
    *,
    provider: LlmProvider,
    model: str,
    page_text: str,
    belge_id: str,
    sayfa: int,
    log_path: Path,
    prices: Mapping[str, ModelPrice],
    prompt_version: int = 2,
    prompts_dir: Path = Path("prompts"),
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> PlanExtraction:
    """Read the plan table and the income sentences of one page, then check them."""
    answer = _ask(
        prompt_name="fon_plan",
        schema=PlanSayfasiCikti,
        provider=provider,
        model=model,
        page_text=page_text,
        belge_id=belge_id,
        log_path=log_path,
        prices=prices,
        prompt_version=prompt_version,
        prompts_dir=prompts_dir,
        now=now,
    )
    plans = build_plan_rows(answer, belge_id, sayfa)
    income = build_income(answer.gelir, belge_id, sayfa) if answer.gelir is not None else None
    problems = plan_page_problems(plans, income, {sayfa: page_text})
    return PlanExtraction(plans=plans, income=income, problems=problems)


@dataclass(frozen=True)
class IncomeExtraction:
    income: FonGeliri | None
    problems: list[Problem]


def extract_income_page(
    *,
    provider: LlmProvider,
    model: str,
    page_text: str,
    belge_id: str,
    sayfa: int,
    log_path: Path,
    prices: Mapping[str, ModelPrice],
    prompt_version: int = 2,
    prompts_dir: Path = Path("prompts"),
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> IncomeExtraction:
    """Read only the income sentences of a page. Some reports print the plan table and the
    income on different pages. It uses the plan prompt; plan rows in the answer are ignored."""
    answer = _ask(
        prompt_name="fon_plan",
        schema=PlanSayfasiCikti,
        provider=provider,
        model=model,
        page_text=page_text,
        belge_id=belge_id,
        log_path=log_path,
        prices=prices,
        prompt_version=prompt_version,
        prompts_dir=prompts_dir,
        now=now,
    )
    if answer.gelir is None:
        return IncomeExtraction(
            income=None,
            problems=[Problem("income_not_found", f"Sayfa {sayfa}'da halka arz geliri bulunamadı")],
        )
    income = build_income(answer.gelir, belge_id, sayfa)
    return IncomeExtraction(
        income=income, problems=plan_page_problems([], income, {sayfa: page_text})
    )


def extract_usage_page(
    *,
    provider: LlmProvider,
    model: str,
    page_text: str,
    belge_id: str,
    sayfa: int,
    log_path: Path,
    prices: Mapping[str, ModelPrice],
    income: FonGeliri | None = None,
    prompt_version: int = 3,
    prompts_dir: Path = Path("prompts"),
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> UsageExtraction:
    """Read the usage table of one page. Pass the income of the plan page to check the shares."""
    answer = _ask(
        prompt_name="fon_kullanim",
        schema=KullanimSayfasiCikti,
        provider=provider,
        model=model,
        page_text=page_text,
        belge_id=belge_id,
        log_path=log_path,
        prices=prices,
        prompt_version=prompt_version,
        prompts_dir=prompts_dir,
        now=now,
    )
    rows, total = build_usage_rows(answer, belge_id, sayfa)
    problems = usage_page_problems(rows, total, income, {sayfa: page_text})
    return UsageExtraction(rows=rows, total=total, problems=problems)
