"""Run the offering-summary extractor on pages of a prospectus PDF (real LLM calls).

Manual check, not part of the pipeline.
Usage: uv run python scripts/run_izahname.py ATTACHMENT_ID 34 35 36 [--model NAME]
"""

import argparse
from pathlib import Path

from arzname.config import get_settings
from arzname.extract.izahname import extract_summary
from arzname.llm.client import RetryingProvider
from arzname.llm.gemini import create_gemini_provider
from arzname.parse.ocr import ocr_page, tesseract_runner
from arzname.parse.pdf import parse_pdf, render_page_png

LOG_PATH = Path("data/llm_calls.jsonl")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("attachment_id")
    parser.add_argument("pages", type=int, nargs="+", help="1-based PDF pages of the summary")
    parser.add_argument("--model")
    parser.add_argument("--scanned", action="store_true", help="read page images (no text layer)")
    args = parser.parse_args()

    settings = get_settings()
    provider = RetryingProvider(create_gemini_provider(settings))
    runner = tesseract_runner(Path("data/tessdata"))
    pdf = Path(f"data/raw/attachment/{args.attachment_id}.pdf")
    images = {n: render_page_png(pdf, n) for n in args.pages} if args.scanned else None
    ocr = (
        {
            n: ocr_page(pdf, n, Path(f"data/ocr/izahname_{args.attachment_id}"), runner)
            for n in args.pages
        }
        if args.scanned
        else None
    )
    pages = (
        {n: "" for n in args.pages}
        if args.scanned
        else {n: parse_pdf(pdf).pages[n - 1].text for n in args.pages}
    )
    result = extract_summary(
        provider=provider,
        model=args.model or settings.llm_model_extract,
        pages=pages,
        images=images,
        ocr_pages=ocr,
        belge_id=args.attachment_id,
        log_path=LOG_PATH,
        prices={},
    )
    if result.summary is None:
        print("NO SUMMARY")
    else:
        print(
            result.summary.model_dump_json(
                indent=1, exclude={"plan": {"__all__": {"oran_alt": {"kaynak"}}}}
            )
        )
    print(f"problems: {len(result.problems)}")
    for problem in result.problems:
        print(f"  [{problem.code}] {problem.message}")


if __name__ == "__main__":
    main()
