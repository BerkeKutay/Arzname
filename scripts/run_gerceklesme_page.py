"""Run the realization-table extractor on ONE page of an already parsed PDF.

Manual check, not part of the pipeline: it makes one real LLM call (see the model in .env).
Usage: uv run python scripts/run_gerceklesme_page.py data/parsed/realization_2026q1.json 6
"""

import argparse
from pathlib import Path

from arzname.config import get_settings
from arzname.extract.gerceklesme import extract_page
from arzname.llm.client import RetryingProvider
from arzname.llm.gemini import create_gemini_provider
from arzname.parse.pdf import ParsedDocument

LOG_PATH = Path("data/llm_calls.jsonl")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parsed_json", type=Path)
    parser.add_argument("page", type=int, help="1-based PDF page number")
    parser.add_argument("--prompt-version", type=int, default=5)
    parser.add_argument("--model", help="model name; default is LLM_MODEL_EXTRACT from .env")
    args = parser.parse_args()

    settings = get_settings()
    if settings.llm_provider != "gemini":
        raise SystemExit("This script only knows the gemini provider for now.")

    parsed = ParsedDocument.model_validate_json(args.parsed_json.read_text(encoding="utf-8"))
    page = parsed.pages[args.page - 1]
    belge_id = Path(parsed.source_file).stem  # the KAP attachment id

    result = extract_page(
        prompt_version=args.prompt_version,
        provider=RetryingProvider(create_gemini_provider(settings)),
        model=args.model or settings.llm_model_extract,
        page_text=page.text,
        belge_id=belge_id,
        sayfa=args.page,
        log_path=LOG_PATH,
        prices={},  # no known price: the log stores cost as unknown
    )

    for row in result.rows:
        print(
            f"{row.kalem}: forecast {row.tahmin.deger} / actual {row.gerceklesen.deger}"
            f" ({row.tahmin.olcek} {row.tahmin.birim}), stated ratio:"
            f" {row.belge_orani.deger if row.belge_orani else None}"
        )
    print(f"\nRows: {len(result.rows)}, problems: {len(result.problems)}")
    for problem in result.problems:
        print(f"  [{problem.code}] {problem.message}")


if __name__ == "__main__":
    main()
