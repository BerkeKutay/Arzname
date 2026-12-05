# Evaluation result

Run: 2026-12-05 20:09 UTC. Model: `gemini-3.5-flash-lite` (provider: gemini, free tier).
Answer keys: `eval/gold/*.json`, hand-checked drafts (see their `_comment`).

| Document | Kind | Values | Correct | Wrong | Missing | Extra | Accuracy | Validator problems | Seconds | Tokens in/out |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| heldout_ftr_albtn_p26 | ftr | 42 | 42 | 0 | 0 | 49 | 100.0% | 0 | 8 | 1689/2937 |
| heldout_fund_albtn | fund | 24 | 24 | 0 | 0 | 0 | 100.0% | 2 | 3 | 3673/1133 |
| heldout_realization_albtn_h1 | realization | 20 | 0 | 0 | 20 | 0 | 0.0% | 1 | 3 | 2331/999 |

**Number accuracy overall: 66/86 = 76.7%** (target in CLAUDE.md: at least 98%).
Advice-language violations in 4 summary files: **0** (target 0).
