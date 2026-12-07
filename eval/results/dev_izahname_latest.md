# Evaluation result

Run: 2026-12-07 11:49 UTC. Model: `gemini-3.5-flash-lite` (provider: gemini, free tier).
Answer keys: `eval/gold/*.json`, hand-checked drafts (see their `_comment`).

| Document | Kind | Values | Correct | Wrong | Missing | Extra | Accuracy | Validator problems | Seconds | Tokens in/out |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| izahname_albtn | izahname | 13 | 1 | 0 | 12 | 0 | 7.7% | 1 | 43 | 0/0 |
| izahname_citas | izahname | 17 | 17 | 0 | 0 | 0 | 100.0% | 1 | 18 | 5828/1307 |
| izahname_hrket | izahname | 15 | 11 | 4 | 0 | 0 | 73.3% | 1 | 10 | 7904/1052 |

**Number accuracy overall: 29/45 = 64.4%** (target in CLAUDE.md: at least 98%).
Advice-language violations in 5 summary files: **0** (target 0).
