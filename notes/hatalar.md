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

## 2026-12-05 - HRKET fund usage report (4 pages), gemini-3.5-flash-lite

| Page | Prompt | What | Values | Wrong | Validator problems |
| --- | --- | --- | --- | --- | --- |
| 3 | fon_plan.v1 | 3 planned purposes (ranges) + 4 income amounts | 6 shares + 4 amounts | 0 | 0 |
| 4 | fon_kullanim.v1 | 3 usage rows + total row | 3 shares + 12 amounts | 0 | 0 |

- Python checks passed on the real data: used + remaining = total for every row, rows add up to the total row, gross - actual costs = net (1.344.000.000 - 42.336.000 = 1.301.664.000), the table total equals the net funds, every share matches amount / net within 0.5 points, and the planned ranges can add up to 100.
- Hand check against the document: all numbers match.
- Found while writing the checks (not by the LLM): our number matcher read "(%55)" as the unparsable token "55)" and the range "%20-25" as 20 and -25. Fixed with tests before the real run.
- Watch out: in the real page 3 a line break splits "1.301.664.000,00-" and "TL", so a quote with "-TL" does not match the page text. The prompt asks to copy exactly as printed; this worked this time, but it is a weak spot.
- Only prompt v1 was needed this time because the lessons of the first prompt were already in it (contiguous quotes, numbers without currency text).
