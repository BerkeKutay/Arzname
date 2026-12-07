"""Read the offering summary of a prospectus (SPK summary, section "E—HALKA ARZ").

Same split as the other extractors: the LLM copies text page by page, Python parses the
numbers, adds the source and checks them. The summary spans a few pages, so every page is
asked separately (the source of a number is the page it was printed on) and the answers are
merged: for each item the first page that states it wins.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from arzname.extract.fon import _amount, _ask, _percent, parse_percent_range
from arzname.llm.client import LlmProvider
from arzname.llm.log import ModelPrice
from arzname.parse.ocr import ocr_page, tesseract_runner
from arzname.parse.pdf import parse_pdf, render_page_png
from arzname.schemas import Deger, FonGeliri, FonKullanimPlani, Kaynak
from arzname.schemas.cikti import OzetDegerCikti, OzetSayfasiCikti, PlanSatiriCikti
from arzname.schemas.izahname import HalkaArzYapisi, IzahnameOzeti
from arzname.utils.numbers import parse_tr_number
from arzname.validate.checks import Problem
from arzname.validate.izahname_checks import summary_problems

_ITEMS = (
    "sermaye_artirimi_adet",
    "ortak_satisi_adet",
    "toplam_adet",
    "halka_aciklik_oncesi",
    "halka_aciklik_sonrasi",
    "brut_gelir",
    "net_gelir",
    "sirket_maliyeti",
    "fiyat",
)


MAX_RETRIES = 2  # CLAUDE.md section 5: a bad answer is asked again at most twice


def _ask_page(**kwargs: Any) -> OzetSayfasiCikti:
    """Ask one page. The model sometimes breaks the schema (a quote over the length limit);
    a new answer usually fits, so a schema error is retried before it is raised."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            return _ask(**kwargs)
        except ValidationError:
            if attempt == MAX_RETRIES:
                raise
    raise AssertionError("unreachable")


@dataclass(frozen=True)
class SummaryExtraction:
    summary: IzahnameOzeti | None  # None if a required item (share counts) was not found
    problems: list[Problem]


def read_summary_pages(
    pdf: Path,
    belge_id: str,
    numbers: Sequence[int],
    scanned: bool,
    ocr_dir: Path = Path("data/ocr"),
) -> dict[str, Any]:
    """The page inputs of `extract_summary` for a PDF: page texts for a text-layer document,
    page images plus Tesseract text (local, cached on disk) for a scanned one."""
    if not scanned:
        pages = parse_pdf(pdf).pages
        return {"pages": {n: pages[n - 1].text for n in numbers}}
    runner = tesseract_runner(Path("data/tessdata"))
    return {
        "pages": {n: "" for n in numbers},
        "images": {n: render_page_png(pdf, n) for n in numbers},
        "ocr_pages": {
            n: ocr_page(pdf, n, ocr_dir / f"izahname_{belge_id}", runner) for n in numbers
        },
    }


def fit_quote(text: str, number: str, limit: int = 200) -> str:
    """Cut a long quote to `limit` characters, as a window around the number.

    The result is still an exact piece of the page, and it still contains the number.
    """
    text = text.strip()
    if len(text) <= limit:
        return text
    at = text.find(number)
    if at < 0:
        return text[:limit]
    start = max(0, min(at - (limit - len(number)) // 2, len(text) - limit))
    return text[start : start + limit].strip()


def _merge(
    answers: Sequence[tuple[int, OzetSayfasiCikti]],
) -> tuple[dict[str, tuple[int, OzetDegerCikti]], str, list[tuple[int, PlanSatiriCikti]]]:
    found: dict[str, tuple[int, OzetDegerCikti]] = {}
    plan: list[tuple[int, PlanSatiriCikti]] = []
    unit = "TL"
    for sayfa, answer in answers:
        unit = answer.birim_metni or unit
        for name in _ITEMS:
            item: OzetDegerCikti | None = getattr(answer, name)
            if item is not None and name not in found:
                found[name] = (sayfa, item)
        if answer.plan_satirlari and not plan:  # the plan table sits on one page
            plan = [(sayfa, row) for row in answer.plan_satirlari]
    return found, unit, plan


def build_summary(
    answers: Sequence[tuple[int, OzetSayfasiCikti]], belge_id: str
) -> IzahnameOzeti | None:
    found, unit, plan_rows = _merge(answers)
    if "sermaye_artirimi_adet" not in found or "toplam_adet" not in found:
        return None

    def source(name: str) -> Kaynak:
        sayfa, item = found[name]
        return Kaynak(belge_id=belge_id, sayfa=sayfa, alinti=fit_quote(item.alinti, item.metin))

    def count(name: str) -> Deger | None:
        if name not in found:
            return None
        return Deger(deger=parse_tr_number(found[name][1].metin), birim="adet", kaynak=source(name))

    def percent(name: str) -> Deger | None:
        if name not in found:
            return None
        return _percent(parse_tr_number(found[name][1].metin), source(name))

    def money(name: str) -> Deger | None:
        if name not in found:
            return None
        return _amount(found[name][1].metin, unit, source(name))

    capital, total = count("sermaye_artirimi_adet"), count("toplam_adet")
    assert capital is not None and total is not None  # checked above
    yapi = HalkaArzYapisi(
        sermaye_artirimi=capital,
        ortak_satisi=count("ortak_satisi_adet"),
        toplam=total,
        halka_aciklik_oncesi=percent("halka_aciklik_oncesi"),
        halka_aciklik_sonrasi=percent("halka_aciklik_sonrasi"),
        sirket_maliyeti=money("sirket_maliyeti"),
        fiyat=money("fiyat"),
    )
    net = money("net_gelir")
    income = FonGeliri(brut=money("brut_gelir"), net=net) if net is not None else None
    plans = []
    for sayfa, row in plan_rows:
        kaynak = Kaynak(belge_id=belge_id, sayfa=sayfa, alinti=fit_quote(row.alinti, row.oran))
        low, high = parse_percent_range(row.oran)
        plans.append(
            FonKullanimPlani(
                amac=row.amac,
                oran_alt=_percent(low, kaynak),
                oran_ust=_percent(high, kaynak) if high is not None else None,
            )
        )
    return IzahnameOzeti(yapi=yapi, gelir=income, plan=plans)


def extract_summary(
    *,
    provider: LlmProvider,
    model: str,
    pages: Mapping[int, str],
    images: Mapping[int, bytes] | None = None,
    ocr_pages: Mapping[int, str] | None = None,
    belge_id: str,
    log_path: Path,
    prices: Mapping[str, ModelPrice],
    prompt_version: int = 4,
    prompts_dir: Path = Path("prompts"),
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> SummaryExtraction:
    """Ask each page of the summary, merge the answers, then run the checks.

    Text-layer document: `pages` holds the page texts. Scanned document: pass `images`
    (page number to PNG) and the pages are read by the vision model; `pages` is then only
    used for its page numbers. Pass the Tesseract text as `ocr_pages` to also check that the
    long numbers are on the page (the quote cannot be checked on a scanned page).
    """
    answers = [
        (
            sayfa,
            _ask_page(
                prompt_name="izahname_ozet",
                schema=OzetSayfasiCikti,
                provider=provider,
                model=model,
                page_text=text if images is None else "(The page is the attached image.)",
                images=[images[sayfa]] if images is not None else (),
                belge_id=belge_id,
                log_path=log_path,
                prices=prices,
                prompt_version=prompt_version,
                prompts_dir=prompts_dir,
                now=now,
            ),
        )
        for sayfa, text in pages.items()
    ]
    summary = build_summary(answers, belge_id)
    if summary is None:
        return SummaryExtraction(
            None, [Problem("summary_not_found", "Özet sayfalarında pay adetleri bulunamadı")]
        )
    return SummaryExtraction(
        summary,
        summary_problems(
            summary,
            dict(pages) if images is None else None,
            dict(ocr_pages) if ocr_pages is not None else None,
        ),
    )
