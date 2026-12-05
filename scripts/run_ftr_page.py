"""Read one scanned FTR page with a vision model and compare it with a gold file.

Manual check, not part of the pipeline: one real LLM call with the page as an image.
Usage: uv run python scripts/run_ftr_page.py data/raw/attachment/<id>.pdf 41 \
           eval/gold/ftr_hrket_p41.json [--model NAME]
"""

import argparse
import json
from pathlib import Path

from arzname.config import get_settings
from arzname.extract.ftr import build_forecasts, extract_ftr_page
from arzname.llm.client import RetryingProvider
from arzname.llm.gemini import create_gemini_provider
from arzname.parse.pdf import render_page_png
from arzname.schemas.cikti import FtrTablosuCikti

LOG_PATH = Path("data/llm_calls.jsonl")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("page", type=int, help="1-based PDF page number")
    parser.add_argument("gold", type=Path)
    parser.add_argument("--model", help="model name; default is LLM_MODEL_EXTRACT from .env")
    parser.add_argument("--dpi", type=int, default=200)
    args = parser.parse_args()

    settings = get_settings()
    if settings.llm_provider != "gemini":
        raise SystemExit("This script only knows the gemini provider for now.")
    belge_id = args.pdf.stem

    result = extract_ftr_page(
        provider=RetryingProvider(create_gemini_provider(settings)),
        model=args.model or settings.llm_model_extract,
        image_png=render_page_png(args.pdf, args.page, dpi=args.dpi),
        belge_id=belge_id,
        sayfa=args.page,
        log_path=LOG_PATH,
        prices={},
    )

    gold = json.loads(args.gold.read_text(encoding="utf-8"))
    gold_table = FtrTablosuCikti(
        birim_metni=gold["birim_metni"], yillar=gold["yillar"], satirlar=gold["satirlar"]
    )
    expected = {
        (f.kalem.casefold(), f.yil): f.deger
        for f in build_forecasts(gold_table, belge_id, args.page)
    }
    got = {(f.kalem.casefold(), f.yil): f.deger for f in result.forecasts}

    def same(a: object, b: object) -> bool:
        return (a.deger, a.olcek, a.birim) == (b.deger, b.olcek, b.birim)  # type: ignore[attr-defined]

    wrong = [
        (k, got[k].deger, expected[k].deger)
        for k in expected
        if k in got and not same(got[k], expected[k])
    ]
    missing = [k for k in expected if k not in got]
    exact = len(expected) - len(wrong) - len(missing)

    print(f"Values: {len(got)} read, {len(expected)} in the gold file")
    print(f"Correct: {exact}/{len(expected)}   wrong: {len(wrong)}   missing: {len(missing)}")
    for key, read, truth in wrong:
        print(f"  WRONG {key}: read {read}, gold {truth}")
    for key in missing[:10]:
        print(f"  MISSING {key}")
    print(f"Validator problems: {len(result.problems)}")
    for problem in result.problems:
        print(f"  [{problem.code}] {problem.message}")


if __name__ == "__main__":
    main()
