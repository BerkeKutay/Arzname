# Evaluation result

Run: 2026-12-07 08:35 UTC. Model: `gemini-3.5-flash-lite` (provider: gemini, free tier).
Answer keys: `eval/gold/*.json`, hand-checked drafts (see their `_comment`).

| Document | Kind | Values | Correct | Wrong | Missing | Extra | Accuracy | Validator problems | Seconds | Tokens in/out |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| heldout_ftr_citas_p41 | ftr | 40 | 0 | 0 | 40 | 0 | 0.0% | 1 | 8 | 1689/2959 |
| heldout_fund_citas | fund | 16 | 0 | 0 | 16 | 0 | 0.0% | 1 | 4 | 3503/1272 |
| heldout_realization_citas_q3 | realization | 15 | 15 | 0 | 0 | 0 | 100.0% | 0 | 2 | 2278/724 |

**Number accuracy overall: 15/71 = 21.1%** (target in CLAUDE.md: at least 98%).
Advice-language violations in 4 summary files: **0** (target 0).
