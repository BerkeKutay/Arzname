# Evaluation

`eval/gold/*.json` are answer keys: the cells of a document exactly as printed, written
by hand from the document (the text layer, or the page image for scanned FTRs), never
from model output. `scripts/run_eval.py` runs the extractors on those pages and scores
every value (number, scale and unit must all match). `eval/results/latest.md` is the last
result (numbers only).

Run: `uv run python scripts/run_eval.py` (about 13 free-tier Gemini calls, ~1 minute).
Scoring logic and its tests: `src/arzname/evaluation/score.py`, `tests/test_eval_score.py`.

## How to read the result
- **Wrong** = the model read a different number. **Missing** = the model left a value out.
  **Extra** = values the model returned that the key does not have (the FTR keys hold only
  key rows, so extras there are normal).
- Only values in the key count. The key is a draft until Berke has checked it by hand.

## Honest limits
- **This is a development set, not a test set.** The prompts and parsers were tuned on
  exactly these three IPOs. A high score here does not prove the system works on a new
  IPO. The real test is an IPO that was never used for tuning.
- Three IPOs, three brokers, 10 documents, about 400 values.
- The model's answers vary a little between runs (temperature is already 0): in two runs
  the same İsvea realization table lost 2, then 5 percent rows. Look at the detail file
  (`data/eval/report_*.json`) for which ones.
- The keys were written by Claude, the same assistant that wrote the extraction code.
  Independent checking by a human is still open (see `notes/todo.md`).

## MLflow
Every `run_eval.py` run is logged to MLflow, locally (`data/mlflow.db`, files in `mlruns/`, both git-ignored; no server, no cost). Look at the runs with:

    uv run mlflow ui --backend-store-uri sqlite:///data/mlflow.db

Each run has the tag `set` = `dev` (the 10 files the prompts were tuned on) or `heldout` (files starting with `heldout`, never used for tuning). A run never mixes the two: without `--only` only `dev` runs; `--only heldout` runs the held-out set (table in `eval/results/heldout_latest.md`). Logged: model, provider, prompt files used, accuracy overall and per document, wrong/missing counts, advice violations, seconds, tokens, and the result table + detail JSON as files.
Note: the ALBTN FTR column fix was made after seeing its failure, so the held-out set is no longer clean. The first clean result (24/86 = 27.9%) is in `heldout_albtn.md`.
