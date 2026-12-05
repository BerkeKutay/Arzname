"""FTR forecast table vs realization report: find the page, read both, compare.

Manual check, not part of the pipeline. Two real LLM calls (free tier, model from .env).
Usage: uv run python scripts/run_ftr_cross.py <ftr.pdf> <ftr_ocr_dir> \
           <realization_parsed.json> <realization_page> [--model NAME]
The FTR page is chosen by the keyword finder from the cached OCR text; if the cache is
empty, the whole FTR is OCR'd once with Tesseract (needs data/tessdata/tur.traineddata).
"""

import argparse
from pathlib import Path

from arzname.analysis.gerceklesme import compare, describe
from arzname.config import get_settings
from arzname.extract.ftr import extract_ftr_page
from arzname.extract.gerceklesme import extract_page
from arzname.llm.client import RetryingProvider
from arzname.llm.gemini import create_gemini_provider
from arzname.parse.finder import find_ftr_table_pages
from arzname.parse.ocr import ocr_page, read_cached_pages, tesseract_runner
from arzname.parse.pdf import ParsedDocument, render_page_png
from arzname.validate.cross_checks import ftr_vs_realization
from arzname.validate.language import advice_language_problems

LOG_PATH = Path("data/llm_calls.jsonl")
TESSDATA = Path("data/tessdata")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ftr_pdf", type=Path)
    parser.add_argument("ocr_dir", type=Path)
    parser.add_argument("realization_json", type=Path)
    parser.add_argument("realization_page", type=int)
    parser.add_argument("--model")
    args = parser.parse_args()

    settings = get_settings()
    if settings.llm_provider != "gemini":
        raise SystemExit("This script only knows the gemini provider for now.")
    provider = RetryingProvider(create_gemini_provider(settings))
    model = args.model or settings.llm_model_extract

    pages = read_cached_pages(args.ocr_dir)
    if not pages:
        import pymupdf

        with pymupdf.open(args.ftr_pdf) as doc:
            count = doc.page_count
        runner = tesseract_runner(TESSDATA)
        pages = {p: ocr_page(args.ftr_pdf, p, args.ocr_dir, runner) for p in range(1, count + 1)}

    ranked = find_ftr_table_pages(pages)
    print("Finder, best first:", [(r.page, r.score) for r in ranked[:4]])
    best = ranked[0].page

    ftr = extract_ftr_page(
        provider=provider,
        model=model,
        image_png=render_page_png(args.ftr_pdf, best),
        belge_id=args.ftr_pdf.stem,
        sayfa=best,
        log_path=LOG_PATH,
        prices={},
    )
    print(f"FTR page {best}: {len(ftr.forecasts)} values, {len(ftr.problems)} problems")
    for problem in ftr.problems:
        print(f"  [{problem.code}] {problem.message}")

    parsed = ParsedDocument.model_validate_json(args.realization_json.read_text(encoding="utf-8"))
    page_text = parsed.pages[args.realization_page - 1].text
    real = extract_page(
        provider=provider,
        model=model,
        page_text=page_text,
        belge_id=Path(parsed.source_file).stem,
        sayfa=args.realization_page,
        log_path=LOG_PATH,
        prices={},
    )
    print(f"Realization page {args.realization_page}: {len(real.rows)} rows, "
          f"{len(real.problems)} problems")  # fmt: skip

    result = ftr_vs_realization(ftr.forecasts, real.rows)
    print("CROSS-DOCUMENT")
    print(f"  equal in both documents ({len(result.matched)}): {', '.join(result.matched)}")
    for problem in result.problems:
        print(f"  [{problem.code}] {problem.message}")

    print("FORECAST VS ACTUAL")
    for row in real.rows:
        line = describe(compare(row))
        print(f"  {line}")
        for problem in advice_language_problems(line):
            print(f"  [{problem.code}] {problem.message}")


if __name__ == "__main__":
    main()
