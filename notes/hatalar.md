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

## 2026-12-05 - HRKET FTR (scanned, 56 pages), PDF page 41, vision model

| Method | Result |
| --- | --- |
| Tesseract OCR (Turkish, 300 dpi) | Garbage numbers in the table, for example FAVÖK row `33.045 | «2.522 | soz | ses2a | 6a747 | zosos`. Text pages are readable but "%" is often read as a digit ("%96,24" became "9623,24"). |
| Vision model (gemini-3.5-flash-lite, prompt ftr_tahmin.v1, 200 dpi image) | 130 of 130 values equal to the gold file, 0 wrong, 0 missing (1,689 input and 2,716 output tokens, 7.2 s, free tier). |

- The gold file `eval/gold/ftr_hrket_p41.json` is my own reading of the page image (zoom-checked), so it is not fully independent of the model. Independent support: FTR 2026 net sales 125.438, FVÖK 39.342 and FAVÖK 50.471 are exactly the annual forecast numbers in the realization report (a different document with a text layer), and 50.471 / 125.438 = 40.24%, the margin that report prints.
- **A real inconsistency in the document:** the printed yearly growth for 2029 (%10,2) and 2030 (%10,1) does not match the sales (181.310 / 164.310 = 10.35%, 199.246 / 181.310 = 9.89%). I zoomed into the image to make sure it is not a misreading. All other 7 growth values and all 20 margin values agree with the sales within 0.1 point. Our checker reports exactly these two.
- The quote of a value read from an image cannot be searched in text (the page has none). For scans we check that the numbers agree with each other instead (growth, margins, consecutive years). The weakness: a wrong number that still fits all these checks is not found. A second model run or a human check of the important cells is the answer later.

## Second IPO: Ekinciler (EKDMR), 2026-12-05 — does the code generalise?

Documents found by web search (KAP notification ids), downloaded politely (4 PDFs, text layer, no OCR needed):
realization report Aug (1647239) and Nov (1694041); fund report Aug (1647238) and Nov (1694036).
The A1 Capital FTR itself was NOT found by search yet.

| Part | Result |
| --- | --- |
| Realization report (page 4 of both) | Different layout (6-month forecast, ratio, annual forecast; "Bin ABD Doları"; no "(T)/(G)"). Prompt v2 and the unit parser failed at first (`Cannot read scale and unit`, then empty forecast cells for margin rows). After unit aliases, rows without a forecast cell skipped in code and prompt v3 (column chosen by period): Aug 3 rows, Nov 3 rows, 0 problems, printed ratios match ours. HRKET unchanged with v3 (7 rows, 0 problems). |
| Fund report | Does NOT fit our schemas: one table (purpose, %, planned amount, used amount), single percents (no ranges), no remaining column, income sentence has only net. Needs a schema decision. |
| Cross-check FTR vs realization | The "first number after the label is the annual forecast" rule is wrong for this layout (annual forecast is the LAST column). Needs an explicit `yillik_tahmin` field instead of reading the quote. |

### Update (same day): FTR of the second IPO, and the schema changes

| Problem | What happened | Fix |
| --- | --- | --- |
| Unit line `(000 ABD Doları)` | `Cannot read scale and unit` | "000" counts as thousands. |
| Year labels `2026P` | `int("2026P")` fails | strip the P suffix. |
| Repeated label "Yıllık Büyüme" (3 times in this table) | The growth check used the LAST row (FAVÖK growth) and reported 7 false mismatches; the summary table merged rows and showed FAVÖK growth under "Yıllık Büyüme" | Growth check uses the first growth row under the sales row; summary table starts a new row when a year repeats. Lesson: a dict keyed by label hides data silently. |
| Fund report with fewer columns | Did not fit the schema | Optional `kalan`, `brut`, `gerceklesen_masraf`; prompts v2. |
| Annual forecast in the LAST column | "First number after the label" gave the wrong number | Explicit `yillik_tahmin`, prompt v4. |

Result: EKDMR summary builds with all four documents `dogrulandi` on the first attempt; HRKET unchanged (FTR still `elle_bakilacak` for its own two growth inconsistencies).
