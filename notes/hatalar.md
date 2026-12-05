# Extraction errors (hand check log)

CLAUDE.md week 2: compare every extracted number with the document and write the errors here.

## 2026-12-05 - HRKET realization report, PDF page 6, gemini-3.5-flash-lite

| Prompt | Rows | Numbers wrong | Validator problems | Cause |
| --- | --- | --- | --- | --- |
| v1 | 7 of 7 | 0 | 19 (`quote_not_on_page`) | The model skipped the annual column inside its quotes, so the quotes were not real text of the page. |
| v2 | 7 of 7 | 0 | 0 | Prompt now asks to copy the whole row with every column. |

Hand check of v2 against the page: all 14 forecast/actual numbers and all 5 stated ratios match the document.

## 2026-12-05 - Same page, prompt v2, three Gemini models (free tier)

| Model | Rows | Numbers wrong | Validator problems | Output tokens | Time |
| --- | --- | --- | --- | --- | --- |
| gemini-3.5-flash-lite | 7 of 7 | 0 | 0 | 705 | 3.9 s |
| gemini-3.5-flash | 7 of 7 | 0 | 0 | 2,639 | 49.4 s |
| gemini-3.8-flash | 7 of 7 | 0 | 0 | 1,309 | 59.4 s |

- All three gave the same correct answer. The bigger models used more "thinking" tokens and were 13 to 15 times slower. For copying a clean text table the cheapest model is enough.
- This is one easy page, so it says little about accuracy. Harder pages (merged cells, scans) are the real test.
- `gemini-3.8-flash` returned a 503 "high demand" error once (Google side); a retry worked. `gemini-3.7-flash` hung without an answer, which showed we had no request timeout. Fixed: 120 s timeout in `llm/gemini.py`.
- Still to do: retry on temporary errors (503), and the Claude Haiku column.
