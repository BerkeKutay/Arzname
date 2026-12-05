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
