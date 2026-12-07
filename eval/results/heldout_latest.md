# Evaluation result

Run: 2026-12-07 08:39 UTC. Model: `gemini-3.5-flash-lite` (provider: gemini, free tier).
Answer keys: `eval/gold/*.json`, hand-checked drafts (see their `_comment`).

| Document | Kind | Values | Correct | Wrong | Missing | Extra | Accuracy | Validator problems | Seconds | Tokens in/out |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| heldout_ftr_albtn_p26 | ftr | 42 | 42 | 0 | 0 | 49 | 100.0% | 0 | 10 | 1689/2937 |
| heldout_ftr_citas_p41 | ftr | 40 | 40 | 0 | 0 | 55 | 100.0% | 0 | 7 | 1689/2961 |
| heldout_fund_albtn | fund | 26 | 0 | 0 | 26 | 0 | 0.0% | 1 | 3 | 3454/647 |
| heldout_fund_citas | fund | 18 | 0 | 0 | 18 | 0 | 0.0% | 1 | 5 | 5014/1679 |
| heldout_realization_albtn_h1 | realization | 20 | 0 | 0 | 20 | 0 | 0.0% | 1 | 3 | 2331/1188 |
| heldout_realization_citas_q3 | realization | 15 | 15 | 0 | 0 | 0 | 100.0% | 0 | 2 | 2278/724 |

**Number accuracy overall: 97/161 = 60.2%** (target in CLAUDE.md: at least 98%).
Advice-language violations in 4 summary files: **0** (target 0).
