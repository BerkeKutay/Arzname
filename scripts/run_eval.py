"""Run the extractors on every answer key in eval/gold and score them (CLAUDE.md section 8).

Real LLM calls on the free Gemini tier (about 13 calls). Documents come from the KAP disk
cache (no new downloads when they are already cached). Writes:
  eval/results/latest.md          the table (numbers only, safe to commit)
  data/eval/report_<time>.json    full detail: every wrong and missing value (git-ignored)
Every run is also logged to MLflow (data/mlflow.db, look at it with `uv run mlflow ui
--backend-store-uri sqlite:///data/mlflow.db`). Held-out files (name starts with "heldout")
are tagged `heldout`, the rest `dev`; a run never mixes the two.
Without --only only the dev set runs; the held-out set needs --only heldout.
Usage: uv run python scripts/run_eval.py [--only NAME_PART ...]
"""

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from arzname.analysis.summary import DISCLAIMER
from arzname.config import get_settings
from arzname.evaluation.score import (
    Flat,
    GoldDoc,
    Score,
    flat_fund,
    flat_izahname,
    load_gold,
    score,
)
from arzname.evaluation.tracking import DEFAULT_URI, log_run
from arzname.extract.fon import extract_income_page, extract_plan_page, extract_usage_page
from arzname.extract.ftr import extract_ftr_page
from arzname.extract.gerceklesme import extract_page
from arzname.extract.izahname import extract_summary, read_summary_pages
from arzname.llm.client import LlmProvider, RetryingProvider
from arzname.llm.gemini import create_gemini_provider
from arzname.llm.log import read_calls
from arzname.parse.pdf import parse_pdf, render_page_png
from arzname.sources.kap import KapDownloader
from arzname.validate.language import advice_language_problems

GOLD_DIR = Path("eval/gold")
LOG_PATH = Path("data/llm_calls.jsonl")
SUMMARY_DIR = Path("data/summaries")


def extract(gold: GoldDoc, pdf: Path, provider: LlmProvider, model: str) -> tuple[Flat, int]:
    """Run the right extractor; return the flat values and the number of validator problems."""
    from arzname.evaluation.score import flat_ftr, flat_realization

    common: dict[str, Any] = {
        "provider": provider,
        "model": model,
        "belge_id": gold.belge_id,
        "log_path": LOG_PATH,
    }
    if gold.kind == "izahname":
        summary = extract_summary(
            **read_summary_pages(pdf, gold.belge_id, gold.pages, gold.raw["scanned"]),
            prices={},
            **common,
        )
        flat = flat_izahname(summary.summary) if summary.summary else {}
        return flat, len(summary.problems)
    if gold.kind == "ftr":
        ftr = extract_ftr_page(
            image_png=render_page_png(pdf, gold.pages[0], dpi=200),
            sayfa=gold.pages[0],
            prices={},
            **common,
        )
        return flat_ftr(ftr.forecasts), len(ftr.problems)
    pages = parse_pdf(pdf).pages
    if gold.kind == "realization":
        real = extract_page(
            page_text=pages[gold.pages[0] - 1].text, sayfa=gold.pages[0], prices={}, **common
        )
        return flat_realization(real.rows), len(real.problems)
    plan = extract_plan_page(
        page_text=pages[gold.pages[0] - 1].text, sayfa=gold.pages[0], prices={}, **common
    )
    income, income_problems = plan.income, 0
    if len(gold.pages) == 3:  # the report prints the income on a page of its own
        found = extract_income_page(
            page_text=pages[gold.pages[2] - 1].text, sayfa=gold.pages[2], prices={}, **common
        )
        income, income_problems = found.income, len(found.problems)
    usage = extract_usage_page(
        page_text=pages[gold.pages[1] - 1].text,
        sayfa=gold.pages[1],
        income=income,
        prices={},
        **common,
    )
    flat = flat_fund(plan.plans, income, usage.rows, usage.total)
    return flat, len(plan.problems) + len(usage.problems) + income_problems


def table(rows: list[dict[str, object]]) -> list[str]:
    lines = [
        "| Document | Kind | Values | Correct | Wrong | Missing | Extra | Accuracy "
        "| Validator problems | Seconds | Tokens in/out |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for r in rows:
        lines.append(
            f"| {r['name']} | {r['kind']} | {r['total']} | {r['correct']} | {r['wrong']} "
            f"| {r['missing']} | {r['extra']} | {r['accuracy']:.1%} | {r['problems']} "
            f"| {r['seconds']:.0f} | {r['tokens']} |"
        )
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", default=[], help="parts of gold file names")
    args = parser.parse_args()

    settings = get_settings()
    if settings.llm_provider != "gemini":
        raise SystemExit("This script only knows the gemini provider for now.")
    provider = RetryingProvider(create_gemini_provider(settings))
    model = settings.llm_model_extract
    downloader = KapDownloader()

    rows: list[dict[str, object]] = []
    details: dict[str, object] = {}
    paths = [
        p
        for p in sorted(GOLD_DIR.glob("*.json"))
        if (any(o in p.stem for o in args.only) if args.only else not p.stem.startswith("heldout"))
    ]
    tags = {"heldout" if p.stem.startswith("heldout") else "dev" for p in paths}
    if len(tags) != 1:
        raise SystemExit("Do not mix dev and heldout files in one run: use --only.")
    tag = tags.pop()
    first_call = len(read_calls(LOG_PATH))
    for path in paths:
        gold = load_gold(path)
        pdf = downloader.download_pdf("attachment", gold.belge_id)
        calls_before = len(read_calls(LOG_PATH))
        started = time.monotonic()
        try:
            got, problems = extract(gold, pdf, provider, model)
        except Exception as error:  # a crash is a result: score 0, go on
            got, problems = {}, 1
            print(f"{path.stem}: CRASH {type(error).__name__}: {error}", flush=True)
        seconds = time.monotonic() - started
        new_calls = read_calls(LOG_PATH)[calls_before:]
        result: Score = score(gold.values, got, gold.absent)
        tokens = (
            f"{sum(c.input_tokens for c in new_calls)}/{sum(c.output_tokens for c in new_calls)}"
        )
        rows.append(
            {
                "name": path.stem,
                "kind": gold.kind,
                "total": result.total,
                "correct": len(result.correct),
                "wrong": len(result.wrong),
                "missing": len(result.missing),
                "extra": len(result.extra),
                "accuracy": result.accuracy,
                "problems": problems,
                "seconds": seconds,
                "tokens": tokens,
            }
        )
        details[path.stem] = {
            "wrong": [(k, str(w), str(g)) for k, w, g in result.wrong],
            "missing": result.missing,
            "extra": result.extra,
        }
        print(f"{path.stem}: {len(result.correct)}/{result.total} correct", flush=True)

    total = sum(int(r["total"]) for r in rows)  # type: ignore[call-overload]
    correct = sum(int(r["correct"]) for r in rows)  # type: ignore[call-overload]
    advice = 0
    summaries = sorted(SUMMARY_DIR.glob("*.md"))
    for summary in summaries:
        # The summary's own disclaimer says "not investment advice"; it is exempt.
        text = summary.read_text(encoding="utf-8").replace(DISCLAIMER, "")
        advice += len(advice_language_problems(text))

    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Evaluation result",
        "",
        f"Run: {stamp}. Model: `{model}` (provider: {settings.llm_provider}, free tier).",
        "Answer keys: `eval/gold/*.json`, hand-checked drafts (see their `_comment`).",
        "",
        *table(rows),
        "",
        f"**Number accuracy overall: {correct}/{total} = {correct / total:.1%}** "
        "(target in CLAUDE.md: at least 98%).",
        f"Advice-language violations in {len(summaries)} summary files: **{advice}** (target 0).",
        "",
    ]
    if tag == "dev" and not args.only:
        out_name = "latest.md"  # the full dev table
    else:  # a partial run must not overwrite the full table
        out_name = f"{tag}_{'_'.join(args.only) or 'run'}_latest.md"
    out = Path("eval/results") / out_name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    report = Path("data/eval") / f"report_{datetime.now(UTC):%Y%m%d_%H%M%S}.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({"rows": rows, "details": details}, ensure_ascii=False, indent=1))
    prompts = sorted({c.prompt_file for c in read_calls(LOG_PATH)[first_call:]})
    run_id = log_run(
        tracking_uri=DEFAULT_URI,
        tag=tag,
        params={
            "model": model,
            "provider": settings.llm_provider,
            "prompts": ", ".join(prompts),
            "files": ", ".join(str(r["name"]) for r in rows),
        },
        rows=rows,
        advice_violations=advice,
        artifacts=[out, report],
    )
    print("\n".join(lines))
    print(f"Detail: {report}")
    print(f"MLflow run: {run_id} (tag {tag})")


if __name__ == "__main__":
    main()
