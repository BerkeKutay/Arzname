# Evaluation result

Run: 2026-12-05 19:57 UTC. Model: `gemini-3.5-flash-lite` (provider: gemini, free tier).
Answer keys: `eval/gold/*.json`, hand-checked drafts (see their `_comment`).

| Document | Kind | Values | Correct | Wrong | Missing | Extra | Accuracy | Validator problems | Seconds | Tokens in/out |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| heldout_ftr_albtn_p26 | ftr | 42 | 42 | 0 | 0 | 49 | 100.0% | 0 | 8 | 1689/2937 |

**Number accuracy overall: 42/42 = 100.0%** (target in CLAUDE.md: at least 98%).
Advice-language violations in 3 summary files: **0** (target 0).
