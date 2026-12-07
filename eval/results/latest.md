# Evaluation result

Run: 2026-12-07 08:39 UTC. Model: `gemini-3.5-flash-lite` (provider: gemini, free tier).
Answer keys: `eval/gold/*.json`, hand-checked drafts (see their `_comment`).

| Document | Kind | Values | Correct | Wrong | Missing | Extra | Accuracy | Validator problems | Seconds | Tokens in/out |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ftr_ekdmr_p59 | ftr | 76 | 76 | 0 | 0 | 202 | 100.0% | 0 | 13 | 1689/6742 |
| ftr_hrket_p41 | ftr | 130 | 130 | 0 | 0 | 0 | 100.0% | 2 | 20 | 1689/2716 |
| ftr_isvea_p51 | ftr | 40 | 40 | 0 | 0 | 44 | 100.0% | 0 | 8 | 1689/3603 |
| fund_ekdmr_nov | fund | 20 | 20 | 0 | 0 | 0 | 100.0% | 0 | 3 | 2815/1141 |
| fund_hrket | fund | 25 | 25 | 0 | 0 | 0 | 100.0% | 0 | 3 | 3130/1133 |
| fund_isvea | fund | 31 | 30 | 1 | 0 | 1 | 96.8% | 3 | 4 | 3999/1778 |
| realization_ekdmr_aug | realization | 12 | 12 | 0 | 0 | 0 | 100.0% | 0 | 1 | 2235/459 |
| realization_ekdmr_nov | realization | 12 | 12 | 0 | 0 | 0 | 100.0% | 0 | 2 | 2125/458 |
| realization_hrket_q1 | realization | 26 | 26 | 0 | 0 | 0 | 100.0% | 0 | 2 | 1836/836 |
| realization_isvea_h1 | realization | 21 | 16 | 0 | 5 | 0 | 76.2% | 0 | 2 | 2155/685 |

**Number accuracy overall: 387/393 = 98.5%** (target in CLAUDE.md: at least 98%).
Advice-language violations in 4 summary files: **0** (target 0).
