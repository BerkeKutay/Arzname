# Extraction errors (hand check log)

CLAUDE.md week 2: compare every extracted number with the document and write the errors here.

## 2026-12-05 - HRKET realization report, PDF page 6, gemini-3.5-flash-lite

| Prompt | Rows | Numbers wrong | Validator problems | Cause |
| --- | --- | --- | --- | --- |
| v1 | 7 of 7 | 0 | 19 (`quote_not_on_page`) | The model skipped the annual column inside its quotes, so the quotes were not real text of the page. |
| v2 | 7 of 7 | 0 | 0 | Prompt now asks to copy the whole row with every column. |

Hand check of v2 against the page: all 14 forecast/actual numbers and all 5 stated ratios match the document.
