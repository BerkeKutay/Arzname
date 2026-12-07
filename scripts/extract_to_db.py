"""Extract the documents of IPOs listed in ipos.json and save them in the database.

Real LLM calls (free tier). A document that is already `dogrulandi` or `elle_bakilacak` is
skipped unless --force is given. Status, attempts and problems of every document are stored.
Usage: uv run python scripts/extract_to_db.py [--only ISVEA ...] [--kinds izahname ...] [--force]
(The database must exist: uv run alembic upgrade head)
"""

import argparse
import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from arzname.config import get_settings
from arzname.extract.fon import extract_income_page, extract_plan_page, extract_usage_page
from arzname.extract.ftr import extract_ftr_page
from arzname.extract.gerceklesme import extract_page
from arzname.extract.izahname import extract_summary
from arzname.extract.retry import run_with_retries
from arzname.llm.client import RetryingProvider
from arzname.llm.gemini import create_gemini_provider
from arzname.parse.ocr import ocr_page, tesseract_runner
from arzname.parse.pdf import parse_pdf, render_page_png
from arzname.sources.kap import KapDownloader
from arzname.status import Durum
from arzname.store.db import make_engine
from arzname.store.repo import (
    get_document,
    get_or_create_ipo,
    register_document,
    reset_document,
    save_ftr,
    save_fund,
    save_izahname,
    save_realization,
    set_status,
)
from arzname.validate.checks import Problem

LOG_PATH = Path("data/llm_calls.jsonl")


def walk(
    session: Session, doc_id: str, status: Durum, attempts: int, problems: list[Problem]
) -> None:
    """Move a document through the statuses up to its final one."""
    for step in (Durum.INDIRILDI, Durum.AYRISTIRILDI, Durum.CIKARILDI):
        set_status(session, doc_id, step)
    set_status(session, doc_id, status, attempts=attempts, problems=problems)


def do_ftr(
    session: Session, doc_id: str, pdf: Path, spec: dict[str, Any], common: dict[str, Any]
) -> None:
    page = spec["page"]
    image = render_page_png(pdf, page)
    run = run_with_retries(
        lambda: extract_ftr_page(image_png=image, belge_id=doc_id, sayfa=page, **common),
        lambda r: r.problems,
    )
    if run.result:
        save_ftr(session, doc_id, run.result.forecasts)
    walk(session, doc_id, run.status, run.attempts, run.problems)


def do_realization(
    session: Session, doc_id: str, pdf: Path, spec: dict[str, Any], common: dict[str, Any]
) -> None:
    page = spec["page"]
    text = parse_pdf(pdf).pages[page - 1].text
    run = run_with_retries(
        lambda: extract_page(page_text=text, belge_id=doc_id, sayfa=page, **common),
        lambda r: r.problems,
    )
    if run.result:
        save_realization(session, doc_id, run.result.rows)
    walk(session, doc_id, run.status, run.attempts, run.problems)


def do_fund(
    session: Session, doc_id: str, pdf: Path, spec: dict[str, Any], common: dict[str, Any]
) -> None:
    pages = parse_pdf(pdf).pages
    plan_page, usage_page = spec["plan_page"], spec["usage_page"]
    plan_text, usage_text = pages[plan_page - 1].text, pages[usage_page - 1].text
    plan_run = run_with_retries(
        lambda: extract_plan_page(page_text=plan_text, belge_id=doc_id, sayfa=plan_page, **common),
        lambda r: r.problems,
    )
    income = plan_run.result.income if plan_run.result else None
    income_problems: list[Problem] = []
    income_attempts = 0
    income_ok = True
    income_page = spec.get("income_page")  # the report prints the income on a page of its own
    if income_page:
        income_text = pages[income_page - 1].text
        income_run = run_with_retries(
            lambda: extract_income_page(
                page_text=income_text, belge_id=doc_id, sayfa=income_page, **common
            ),
            lambda r: r.problems,
        )
        income = income_run.result.income if income_run.result else None
        income_problems, income_attempts = income_run.problems, income_run.attempts
        income_ok = income_run.status == Durum.DOGRULANDI
    usage_run = run_with_retries(
        lambda: extract_usage_page(
            page_text=usage_text, belge_id=doc_id, sayfa=usage_page, income=income, **common
        ),
        lambda r: r.problems,
    )
    if plan_run.result and usage_run.result:
        save_fund(
            session,
            doc_id,
            plans=plan_run.result.plans,
            income=income,
            usage=usage_run.result.rows,
        )
    good = income_ok and plan_run.status == usage_run.status == Durum.DOGRULANDI
    walk(
        session,
        doc_id,
        Durum.DOGRULANDI if good else Durum.ELLE_BAKILACAK,
        plan_run.attempts + usage_run.attempts + income_attempts,
        [*plan_run.problems, *income_problems, *usage_run.problems],
    )


def do_izahname(
    session: Session, doc_id: str, pdf: Path, spec: dict[str, Any], common: dict[str, Any]
) -> None:
    """The offering summary of the prospectus. A scanned PDF is read from page images."""
    numbers: list[int] = spec["pages"]
    if spec.get("scanned"):
        images = {n: render_page_png(pdf, n) for n in numbers}
        texts = {n: "" for n in numbers}
        runner = tesseract_runner(Path("data/tessdata"))  # local OCR, cached on disk
        ocr = {
            n: ocr_page(pdf, n, Path("data/ocr") / f"izahname_{doc_id}", runner) for n in numbers
        }
    else:
        images = None
        ocr = None
        pages = parse_pdf(pdf).pages
        texts = {n: pages[n - 1].text for n in numbers}
    run = run_with_retries(
        lambda: extract_summary(
            pages=texts, images=images, ocr_pages=ocr, belge_id=doc_id, **common
        ),
        lambda r: r.problems,
    )
    if run.result and run.result.summary:
        save_izahname(session, doc_id, run.result.summary)
    walk(session, doc_id, run.status, run.attempts, run.problems)


STEPS = {
    "ftr": do_ftr,
    "realization": do_realization,
    "fund": do_fund,
    "izahname": do_izahname,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", default=[], help="tickers")
    parser.add_argument("--kinds", nargs="*", default=[], help="only these document kinds")
    parser.add_argument("--force", action="store_true", help="run again, also finished documents")
    args = parser.parse_args()

    settings = get_settings()
    provider = RetryingProvider(create_gemini_provider(settings))
    common: dict[str, Any] = {
        "provider": provider,
        "model": settings.llm_model_extract,
        "log_path": LOG_PATH,
        "prices": {},
    }
    downloader = KapDownloader()
    entries = json.loads(Path("ipos.json").read_text(encoding="utf-8"))

    with Session(make_engine()) as session:
        for entry in entries:
            ticker = entry["ticker"]
            if args.only and ticker not in args.only:
                continue
            ipo = get_or_create_ipo(session, ticker, entry["company"], entry["broker"])
            for kind, step in STEPS.items():
                if args.kinds and kind not in args.kinds:
                    continue
                spec = entry.get(kind)
                if spec is None:  # not every IPO has every document in ipos.json
                    continue
                doc_id = spec["id"]
                register_document(session, doc_id, ipo, kind)
                status = get_document(session, doc_id).status
                finished = status in (Durum.DOGRULANDI.value, Durum.ELLE_BAKILACAK.value)
                if finished and not args.force:
                    print(f"{ticker} {kind}: already {status}, skipped")
                    continue
                if finished:
                    reset_document(session, doc_id)
                step(session, doc_id, downloader.download_pdf("attachment", doc_id), spec, common)
                session.commit()
                final = get_document(session, doc_id)
                print(f"{ticker} {kind}: {final.status}, {final.attempts} attempt(s)")


if __name__ == "__main__":
    main()
