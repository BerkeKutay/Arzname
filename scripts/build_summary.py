"""Build the Markdown summary of one IPO from its four documents (real LLM calls, free tier).

Manual run, not the pipeline yet. Pages of the realization and fund reports are given by
hand; the FTR page is found by the keyword finder.
Usage: uv run python scripts/build_summary.py "Company A.Ş." out.md \
   --ftr FTR.pdf --ocr-dir data/ocr/ftr \
   --realization parsed.json 6 --fund parsed.json 3 4
"""

import argparse
from pathlib import Path
from typing import Any

from arzname.analysis.summary import IpoData, build_summary
from arzname.config import get_settings
from arzname.extract.fon import extract_plan_page, extract_usage_page
from arzname.extract.ftr import extract_ftr_page
from arzname.extract.gerceklesme import extract_page
from arzname.extract.retry import run_with_retries
from arzname.llm.client import RetryingProvider
from arzname.llm.gemini import create_gemini_provider
from arzname.parse.finder import find_ftr_table_pages
from arzname.parse.ocr import read_cached_pages
from arzname.parse.pdf import ParsedDocument, render_page_png
from arzname.validate.cross_checks import ftr_vs_realization

LOG_PATH = Path("data/llm_calls.jsonl")


def load(path: Path) -> ParsedDocument:
    return ParsedDocument.model_validate_json(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("company")
    parser.add_argument("out", type=Path)
    parser.add_argument("--ftr", type=Path, required=True)
    parser.add_argument("--ocr-dir", type=Path, required=True)
    parser.add_argument("--realization", nargs=2, metavar=("JSON", "PAGE"), required=True)
    parser.add_argument(
        "--fund", nargs=3, metavar=("JSON", "PLAN_PAGE", "USAGE_PAGE"), required=True
    )
    args = parser.parse_args()

    settings = get_settings()
    provider = RetryingProvider(create_gemini_provider(settings))
    model = settings.llm_model_extract
    common: dict[str, Any] = {
        "provider": provider,
        "model": model,
        "log_path": LOG_PATH,
        "prices": {},
    }

    ftr_page = find_ftr_table_pages(read_cached_pages(args.ocr_dir))[0].page
    image = render_page_png(args.ftr, ftr_page)
    ftr_run = run_with_retries(
        lambda: extract_ftr_page(image_png=image, belge_id=args.ftr.stem, sayfa=ftr_page, **common),
        lambda r: r.problems,
    )
    ftr = ftr_run.result

    real_doc, real_page = load(Path(args.realization[0])), int(args.realization[1])
    real_id = Path(real_doc.source_file).stem
    real_text = real_doc.pages[real_page - 1].text
    real_run = run_with_retries(
        lambda: extract_page(page_text=real_text, belge_id=real_id, sayfa=real_page, **common),
        lambda r: r.problems,
    )
    real = real_run.result

    fund_doc = load(Path(args.fund[0]))
    plan_page, usage_page = int(args.fund[1]), int(args.fund[2])
    fund_id = Path(fund_doc.source_file).stem
    plan_text = fund_doc.pages[plan_page - 1].text
    plan_run = run_with_retries(
        lambda: extract_plan_page(page_text=plan_text, belge_id=fund_id, sayfa=plan_page, **common),
        lambda r: r.problems,
    )
    plan = plan_run.result
    usage_text = fund_doc.pages[usage_page - 1].text
    usage_run = run_with_retries(
        lambda: extract_usage_page(
            page_text=usage_text,
            belge_id=fund_id,
            sayfa=usage_page,
            income=plan.income if plan else None,
            **common,
        ),
        lambda r: r.problems,
    )
    usage = usage_run.result
    runs = {"FTR": ftr_run, "realization": real_run, "fund plan": plan_run, "fund usage": usage_run}
    for name, run in runs.items():
        print(f"{name}: {run.attempts} attempt(s), status {run.status.value}")
    if ftr is None or real is None or plan is None or usage is None:
        raise SystemExit("An extraction gave no usable answer; see the statuses above.")

    cross = ftr_vs_realization(ftr.forecasts, real.rows)
    data = IpoData(
        sirket=args.company,
        belge_adlari={
            args.ftr.stem: "FTR",
            real_id: "Gerçekleşme raporu",
            fund_id: "Fon kullanım raporu",
        },
        ftr=ftr.forecasts,
        gerceklesme=real.rows,
        planlar=plan.plans,
        kullanim=usage.rows,
        gelir=plan.income,
        belgeler_arasi_eslesen=cross.matched,
        notlar=[
            *ftr.problems,
            *real.problems,
            *plan.problems,
            *usage.problems,
            *cross.problems,
        ],
    )
    text = build_summary(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"Written {args.out}: {len(text)} characters, {len(data.notlar)} notes")


if __name__ == "__main__":
    main()
