"""Run the fund usage extractors on two pages of an already parsed fund usage report.

Manual check, not part of the pipeline: it makes two real LLM calls (model from .env).
Usage: uv run python scripts/run_fon_pages.py data/parsed/fund_usage.json 3 4 [--model NAME]
Pages: the plan page (with the income sentences) and the usage table page.
"""

import argparse
from pathlib import Path
from typing import Any

from arzname.analysis.fon import compare_fund, describe_fund
from arzname.config import get_settings
from arzname.extract.fon import extract_plan_page, extract_usage_page
from arzname.llm.client import RetryingProvider
from arzname.llm.gemini import create_gemini_provider
from arzname.parse.pdf import ParsedDocument
from arzname.validate.language import advice_language_problems

LOG_PATH = Path("data/llm_calls.jsonl")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parsed_json", type=Path)
    parser.add_argument("plan_page", type=int, help="1-based PDF page with the plan and income")
    parser.add_argument("usage_page", type=int, help="1-based PDF page with the usage table")
    parser.add_argument("--model", help="model name; default is LLM_MODEL_EXTRACT from .env")
    args = parser.parse_args()

    settings = get_settings()
    if settings.llm_provider != "gemini":
        raise SystemExit("This script only knows the gemini provider for now.")
    provider = RetryingProvider(create_gemini_provider(settings))
    model = args.model or settings.llm_model_extract

    parsed = ParsedDocument.model_validate_json(args.parsed_json.read_text(encoding="utf-8"))
    belge_id = Path(parsed.source_file).stem  # the KAP attachment id
    common: dict[str, Any] = {
        "provider": provider,
        "model": model,
        "belge_id": belge_id,
        "log_path": LOG_PATH,
        "prices": {},
    }

    plan = extract_plan_page(
        page_text=parsed.pages[args.plan_page - 1].text, sayfa=args.plan_page, **common
    )
    print("PLAN")
    for item in plan.plans:
        high = item.oran_ust.deger if item.oran_ust else "-"
        print(f"  {item.amac}: {item.oran_alt.deger} to {high} %")
    if plan.income:
        i = plan.income
        print(
            f"  income: gross {i.brut.deger if i.brut else None}, estimated costs "
            f"{i.tahmini_masraf.deger if i.tahmini_masraf else None}, "
            f"actual costs {i.gerceklesen_masraf.deger if i.gerceklesen_masraf else None}, "
            f"net {i.net.deger} {i.net.birim}"
        )
    print(f"  problems: {len(plan.problems)}")
    for problem in plan.problems:
        print(f"    [{problem.code}] {problem.message}")

    usage = extract_usage_page(
        page_text=parsed.pages[args.usage_page - 1].text,
        sayfa=args.usage_page,
        income=plan.income,
        **common,
    )
    print("USAGE")
    for row in usage.rows:
        share = row.pay.deger if row.pay else None
        print(
            f"  {row.amac} (share {share}%): total {row.toplam.deger if row.toplam else None}, "
            f"used {row.kullanilan.deger}, remaining {row.kalan.deger if row.kalan else None}"
        )
    if usage.total:
        print(
            f"  TOTAL: {usage.total.toplam.deger if usage.total.toplam else None} "
            f"/ {usage.total.kullanilan.deger} "
            f"/ {usage.total.kalan.deger if usage.total.kalan else None}"
        )
    print(f"  problems: {len(usage.problems)}")
    for problem in usage.problems:
        print(f"    [{problem.code}] {problem.message}")

    if plan.income:
        comparison = compare_fund(plan.plans, usage.rows, plan.income)
        print("PLAN VS USAGE")
        for entry in comparison.items:
            line = describe_fund(entry)
            print(f"  {line}")
            for problem in advice_language_problems(line):
                print(f"    [{problem.code}] {problem.message}")
        for problem in comparison.problems:
            print(f"    [{problem.code}] {problem.message}")


if __name__ == "__main__":
    main()
