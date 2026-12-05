# LLM usage rules

_CLAUDE.md section 07_

## Summary

Log every call (model, prompt version, tokens, cost, time, document id). Prompts live in prompts/ as versioned files. Outputs are always structured JSON checked by Pydantic. Keep a single Haiku request under 100k tokens. Find relevant pages first, then send only those. Monthly budget about 10 USD; ask before any run that may cost more than 1 USD.

## Berke's notes

<!-- Your space. Claude does not edit this part. -->


## What we learned

<!-- Claude adds things here while we work. -->

- Built `llm/`: `prompts.py` (versioned files, markers filled in one pass, missing or unused value raises), `log.py` (JSON Lines call log, cost = tokens x price per million, unknown model = cost None, never a guess), `client.py` (`complete_structured` + `LlmProvider` interface), `gemini.py` (first real provider).
- The LLM only copies text (`schemas/cikti.py`); Python parses numbers, splits "Bin EUR", adds document id and page (`extract/gerceklesme.py`). The validator then checks the quote, the number and the ratio.
- Gemini "thinking" tokens are billed as output, so we count them as output tokens.
- Gemini free tier: Google may use the content to improve its products and humans may read it, so we only send public KAP text. Do not enable billing on the Google project if we want to stay free. Limits change often (forum reports 20 to 500 requests per day), so check AI Studio.
- First real run (2026-12-05): `gemini-3.5-flash-lite`, one page, 1,415 input and 656 output tokens, 3.7 s, $0 on the free tier.
- Prompt v1 gave 19 validator problems with correct numbers: the model shortened each quote by skipping the annual column. Prompt v2 (copy the whole row, every column) gave 7 rows and 0 problems. Lesson: the validator finds prompt problems that a quick look at the numbers does not. A new prompt is a new file, so old logs stay true.

- Providers can now receive page images (`images=[png bytes]`); Gemini gets them as image parts before the instructions. Scanned pages go through this path (`extract/ftr.py`, `prompts/ftr_tahmin.v1.md`, the page rendered at 200 dpi by `parse/pdf.py: render_page_png`).
- OCR plan result (option 3): Tesseract is only good for FINDING pages (keywords such as FAVÖK, Bin EUR, a row of years), not for reading numbers. The vision model reads the numbers.
- Retry: `RetryingProvider` retries 503, 429 and timeouts (2 s, 4 s). Other errors are not retried.

### Page finder and cross-document check (2026-12-05)
- OCR text is only used to rank pages. Score = a row of at least 8 years (+2) plus keywords such as "Serbest Nakit", "Net İşletme", "FAVÖK", a unit line (+1 or +2 each). HRKET: page 41 and page 7 score 8, everything else 3 or less.
- The realization report repeats the annual FTR forecast in its first column, so the same number exists in two independent documents. It is read from the quote of the row (the quote must contain every column, see prompt v2), so no new schema field was needed.
- If the two numbers differ the check reports it; it does not decide which document is right. Different units are reported too, never converted.
