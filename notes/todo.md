# To-do list (do it when the time comes)

## Budget and cost control

Goal: keep the total cost as low as possible (CLAUDE.md §7 says about 10 USD per month at most).

- [ ] **Anthropic spend limit** - before the first real API call, set a monthly limit in the Anthropic Console (Settings -> Limits). Also do not enable auto-reload of credits.
- [ ] **Use a small prepaid balance** - put only a few USD in the account, so a bug cannot cost more.
- [ ] **Free GPU for embeddings** - run `BAAI/bge-m3` on Google Colab (free GPU) when we need to embed many pages, then save the vectors to disk. Compare with running it on the M1 first; for one IPO the M1 is probably enough.
- [x] **Try the Gemini free tier** (first page done 2026-12-05, see notes/hatalar.md; still to do: compare with Claude Haiku) - check the free limits of Gemini Flash / Flash-Lite for extraction, as the cheap alternative to Claude. Compare accuracy, time and cost on the same document (Phase 1 task).
- [x] **Cost log first** (JSON Lines in data/llm_calls.jsonl; moves to a table later) - build the `llm_calls` table (CLAUDE.md §7) before any big run, so we always see what we spent.
- [ ] **Cache every LLM result** - never send the same page twice. Store the answer by (document id, page, prompt version).
- [ ] **Use Batch API for big jobs** - eval runs and the first scan of old IPOs (cheaper, not urgent).

## Security

- [ ] **Rotate the Gemini API key** - the first key was pasted into the chat on 2026-12-05. In Google AI Studio delete it, create a new one, and put it only in `.env`.
- [ ] Do NOT enable billing on the Google project while we use the free tier.

## Other open items

- [ ] Ask KAP (kapdestek@mkk.com.tr) about REST API access and price.
- [ ] Read KAP terms of use about automatic download.
- [x] Choose the first example IPO (HRKET).
- [ ] Decide later: repo public or private (currently public).

## KAP research (found on 2026-12-05)

- [ ] **KAP terms:** still open. Checked the KAP general page and the 2025 KAP directive (MKK). Neither says anything about scraping, bulk download, reuse or commercial use of KAP content. The directive is a rulebook for KAP members (companies); its Article 27 ("Farklı Bir Siteden Yayınlanması") is only a backup-site rule for outages, NOT a reuse rule. Ask MKK (kapdestek@mkk.com.tr) before any public release of KAP data.
- [ ] **KAP API:** an official REST data service exists, but no application steps or API price were found. Ask MKK (kapdestek@mkk.com.tr).
- [ ] **HRKET check:** assumption realization reports exist. Prospectus, FTR and fund usage report are NOT confirmed. Open its KAP page and check all four (backup candidates: Kayseri Seker, Konya Kagit, Bulbuloglu Vinc, OBA Makarnacilik).

## OCR for scanned PDFs (decided 2026-12-05: option 3)

HRKET prospectus and FTR are scanned images (no text). Plan: free Tesseract OCR (Turkish) only to FIND the relevant pages by keyword, then send only those few page images to a vision LLM to read the numbers.

- [ ] Install Tesseract + Turkish language data (ask first: brew install tesseract tesseract-lang).
- [ ] Find the FTR forecast table pages with cheap OCR + keywords.
- [ ] Compare on HRKET FTR: Tesseract alone vs vision LLM (Haiku vs Sonnet, maybe Gemini free tier): number accuracy, cost, time. Ask before any run over 1 USD.
- [ ] Remember: the prospectus attachment is only part 1 (51 pages), the FTR is 56 pages.


### OCR progress (2026-12-05)
- [x] Tesseract installed with brew; the Turkish model (`tur.traineddata`, tessdata_fast, 4 MB) is in `data/tessdata/` (git-ignored). Download it again from https://github.com/tesseract-ocr/tessdata_fast if it is missing.
- [x] OCR of all 56 FTR pages is cached in `data/ocr/ftr/page_NNN.txt` (about 1 minute, free).
- [x] Compare Tesseract alone with the vision model on the FTR forecast table: see `notes/hatalar.md` (vision wins clearly).
- [x] OCR step is code now: `parse/ocr.py` (Tesseract runner + disk cache) and `parse/finder.py` (keyword score). On HRKET the finder ranks page 41 first and page 7 (the executive summary copy of the table) second; the next page scores 3 vs 8.
- [ ] Other FTR tables: revenue projection (pages 42 and 43), valuation summary and weights, discount rate. Needs new schemas.
- [x] Cross-document check in code (`validate/cross_checks.py`): on HRKET, Net Satışlar, FVÖK, FAVÖK and FAVÖK Marjı for 2026 are equal in both documents (`scripts/run_ftr_cross.py`). Not compared: items only one document has (Brüt Kar, FVÖK Marjı).
- [ ] Idea: page 7 repeats part of the same table as text-like OCR; reading both pages and comparing them would be a second independent check of the FTR numbers.

## Analysis (2026-12-05)
- [x] `analysis/gerceklesme.py`: own ratio and difference per row, printed ratio kept for comparison, plain Turkish sentence (`describe`); `validate/language.py` scans generated text for advice words. HRKET Q1 2026: all 7 rows produced; our ratios match the printed ones within rounding.
- [x] `analysis/fon.py`: plan range vs our share (allocated amount / net funds); purposes paired by name similarity (threshold 0.75, one-to-one), unpaired ones reported as problems, never guessed. HRKET: 3/3 paired, all shares inside the planned ranges (55 / 22.5 / 22.5).
- [x] `analysis/summary.py` + `scripts/build_summary.py`: one Turkish Markdown page per IPO (FTR table, realization lines, fund lines, cross-document matches, check notes, document legend). HRKET output is in `data/summaries/hrket.md` (git-ignored: KAP redistribution terms are still open).
- [x] `Problem.message` texts are Turkish now (codes stay English).
- [ ] Quote check failed once in the summary run (`quote_not_on_page` for the net funds sentence, page 3): the LLM quote differs a little between runs (line-broken "-TL"). Idea: try to repair the quote (find the nearest page text) or retry, up to 2 times, as CLAUDE.md section 5 says.
- [ ] Next (old item, kept):  Open: plan shares are read as a share of NET funds (our assumption; the report text says "fonun").

## Retry and status (2026-12-05)
- [x] `status.py` (Durum + allowed moves), `extract/retry.py` (max 2 retries, keeps the best attempt, stops early when a retry returns the same problems). Quote check now ignores a line break after a digit-hyphen ("00-\nTL"). HRKET summary run: realization, fund plan, fund usage verified on the first attempt; FTR ends in `elle_bakilacak` after 2 attempts because the document itself has two growth inconsistencies (this is the intended outcome, a human looks).
- [ ] Next: store the status per document (needs SQLAlchemy: ask Berke), translate problem messages to Turkish, second IPO.

## Second IPO (Ekinciler / EKDMR) — 2026-12-05
- [x] Realization report works on a second layout after: unit aliases ("Bin ABD Doları"), skipping rows without a forecast cell, prompt v3 (default).
- [x] Fund report: `kalan`, `brut`, `gerceklesen_masraf` are now optional; prompts fon_plan.v2 and fon_kullanim.v2 (Berke approved). Ekinciler Nov: 4 purposes, 0 problems.
- [x] Cross-check: explicit `yillik_tahmin` field (realization prompt v4); the quote parsing stays only as a fallback for old extractions.
- [x] EKDMR FTR found (Berke gave the id: notification 1603869, attachment 4028328c9d7b22d2019e0b0fece55587, scanned, 72 pages, A1 Capital, 09.05.2026; the prospectus notification is 1603859). Finder picks page 59 alone; vision read 334 values, 0 problems; 3 items equal across FTR and realization.
- [x] FTR row units: "(Gün)" rows get unit `gün` (new Birim), "(%)" and "Marj" rows get `%` even without a sign. Still open: coefficients ("İndirgeme Katsayısı/Faktörü", "İndirgeme Dönemi") carry the table currency.
- [ ] `ftr_vs_realization` keys by (label, year): repeated labels in an FTR could collide (first/last wins). Fixed for growth check and summary table only.
- [ ] Rebuild data/summaries/ekdmr.md after the summary-table fix (needs 4 free-tier LLM calls).
- [ ] Find the A1 Capital FTR notification id for EKDMR (search did not show it; KAP company page is JavaScript).

## Third IPO (İsvea Seramik / Halk Yatırım) — 2026-12-05
- Found by neighbour-id search around the prospectus notification (FTR notification 1620821, attachment 4028328c9ec11d3d019efffe1d17505f, scanned, 71 pages; realization 1656160; fund 1657070).
- [x] FTR: finder picks page 51; vision read 84 values, 0 problems (two cells checked by arithmetic: Kira Gelirleri 2028, FAVÖK 2029). New: "2026/09*" partial-year column is skipped; footnote marks after years ("2027T") ignored.
- [x] Realization (page 4, prose-plus-table, columns Tam Yıl / 6 Aylık / Gerçekleşme): 5 rows, 0 problems after: unit line "(TL)", "-2,8 puan" cell is not a ratio (prompt v5).
- [ ] Cross-check compared 0 items: the FTR has only the 9-month remainder of 2026. A full-year comparison would need Q1 actuals (not in these documents). Idea: compare against the realization's "Tam Yıl" column only when the FTR has a full year.
- [x] Fund usage table with min–max amount ranges: `FonKullanimDurumu` has `toplam` OR `toplam_alt`/`toplam_ust` (Berke chose option A); prompt fon_kullanim.v3; range rows are checked against the plan share (`planned_range_mismatch`) and get no inside/outside verdict.
- [x] Summaries rebuilt for HRKET, EKDMR, ISVEA (data/summaries/*.md): EKDMR and ISVEA all four documents `dogrulandi` on the first attempt; HRKET FTR `elle_bakilacak` (its own two growth inconsistencies); HRKET fund plan needed a retry.

## Evaluation set — 2026-12-05
- [x] 10 answer keys in `eval/gold` (3 FTR pages from images, 3 realization-type tables, 3 fund reports + HRKET FTR), scoring module + runner (`scripts/run_eval.py`), result in `eval/results/latest.md`.
- Result (two runs): 391/393 = 99.5% and 388/393 = 98.7%; wrong numbers: 0. Misses are percent rows left out of İsvea's realization table, and they differ per run.
- Advice-language scan on the 3 summaries: 0 violations (the runner exempts the summary's own disclaimer, as the unit test does).
- [ ] Berke: check the gold files by hand (at least the FTR keys against the PDF images).
- [ ] Held-out test: add a 4th IPO that is NEVER used for prompt tuning, run it once, report that number. This is the number that means something.
- [ ] The extractor sometimes drops percent rows (margin, expense/sales) of a realization table. Decide whether to change the prompt; do it only after the held-out set exists, so we do not tune on the test.
- [ ] MLflow (new dependency, ask Berke) once we want runs compared over time; for now the Markdown result is enough.
- [ ] Haiku/Sonnet vs Gemini comparison can reuse `run_eval.py` with another provider (postponed, no Claude spend).

## Held-out IPO: ALBTN (Albayrak Hazır Beton) — never used for tuning
Rule: extractors are frozen. Run once, report the number, put failures in "known limits". Fix only what fails in at least 2 IPOs.
- Prospectus: notifications 1634722–1634726 (5 parts). FTR (Tacirler Yatırım, scanned, 84 + 44 pages): notification 1634744, attachments 4028328d9f52dddc019f71e86cf94235 (part 1) and 4028328d9f52dddc019f71e86d2d4236 (part 2).
- Realization reports: 1650579 (30.06.2026, 4028328d9f52dddc01a0010a5095500c) and 1695244 (30.09.2026, 4028328ca17e4f5e01a1c0d84f1b19ba, 12 pages). Fund usage report: 1695243 (4028328ca17e4f5e01a1c0d586ac18b0, 5 pages, text layer).
- Found by neighbour-id scan around 1634722 and 1695244 (about 44 requests, cached).
- [x] Held-out run done once (2026-12-05, extractors frozen): 24/86 = 27.9% — see `eval/results/heldout_albtn.md`. Fund report 24/24 (100%, 0 wrong). FTR and realization each CRASHED (score 0). Wrong numbers: 0. Advice violations: 0.
- Known limits found (not fixed, by the rule above):
  1. FTR: trailing column "Baz Yıl" (base year, not a year) makes `_year` raise. Similar to ISVEA's "Uç Değer", which only worked because the model happened to leave it out. Fix candidate (seen in 2 IPOs): skip non-year header columns.
  2. Realization: ratio column headed "%" prints numbers without a % sign ("30,12"); schema rejects it. Layout also prints only the ANNUAL forecast (no period forecast) and splits one table over two pages (9–10). Only 1 IPO so far.
  3. Finder: ranked page 16 (profitability ratios) first for the FTR; the real forecast tables are pages 21, 26, 27 of part 2. Pipeline picks `[0]`, so it would extract the wrong page. 1 IPO so far.
  4. Fund report: income (brüt/net) is on the usage page, not the plan page, so `gelir` is None on the plan page (handled in the key as None).
- Decision pending (Berke): fix #1 only (rule: 2 IPOs) and re-run on a 5th IPO, or accept and move on.
- [x] Fixed limit #1 only (2026-12-05): header columns with no digit ("Baz Yıl", "Uç Değer", "Devam Eden Değer") are skipped; garbled headers with digits still raise. Re-run of the ALBTN FTR: 42/42 (`eval/results/heldout_albtn_after_baz_yil_fix.md`). This is NOT a clean held-out number any more (the fix targeted this document). The clean held-out result stays 24/86 = 27.9%. Limits #2–#4 are still open. Next clean test needs a 5th IPO.

## Database (done 2026-12-05)
- [x] SQLAlchemy 2 + Alembic added. SQLite file `data/arzname.db` (git-ignored). Create it with `uv run alembic upgrade head`.
- [x] Tables: `ipo`, `document` (status, attempts, problems), `record`, `value`, `llm_call`. Deviation from the plan: two generic tables (`record` + `value`) instead of five typed ones: same source rule (NOT NULL + CHECK sayfa>=1 and 1–200 char quote, foreign keys on), simpler code.
- [x] `store/repo.py`: save/load for FTR, realization, fund; status changes go through `can_move`; re-saving replaces; `import_llm_calls` (131 calls, 225k in / 215k out tokens, all free tier).
- [x] `ipos.json` (4 IPOs: ticker, company, broker, document ids, pages). `scripts/extract_to_db.py` (LLM + DB) and `scripts/summary_from_db.py` (no LLM). Replaces `scripts/build_summary.py` (deleted).
- Result in the DB: 12 documents; 9 `dogrulandi`; `elle_bakilacak`: HRKET FTR (document's own growth inconsistencies), ALBTN realization (known limit #2) and ALBTN fund (limit #4: validator cannot check shares without income on the plan page).
- Open: MLflow next. Update CLAUDE.md "Mevcut durum" (DB layer done) when MLflow is finished.

## MLflow (done 2026-12-05)
- [x] `mlflow` added. `evaluation/tracking.py` (`log_run`) + `run_eval.py` logs every run (tag `dev` / `heldout`, params: model + prompt files, metrics per document and overall, artifacts: table + detail JSON). Local only: `data/mlflow.db`, `mlruns/` (git-ignored). View: `uv run mlflow ui --backend-store-uri sqlite:///data/mlflow.db`.
- First logged runs: dev 388/393 = 98.7% (0 wrong); heldout (ALBTN, after the Baz Yıl fix) 66/86 = 76.7% (realization crashes, limit #2). Not a clean held-out number.
- Open: CLAUDE.md "Mevcut durum" update (DB + MLflow done); a 5th IPO for a clean held-out test; limits #2–#4; GitHub Actions CI; Berke's hand-check of gold files; rotate Gemini key.

## Held-out IPO 2: CITAS (Çitlekçi Mağazacılık, FTR by Tera Yatırım) — clean test (2026-12-07)
- Documents (all on KAP, found by neighbour-id scan 1644755–1644791 + web search): prospectus 1644757; FTR 1644777 (4028328d9f52dddc019fd80b4e740b56, text-layer PDF, 58 pages, key table page 41 = the finder's top page); fund usage report 05.11.2026 (4028328da17e515f01a1ac2e3b1f0547, 5 pages, table on p. 4); realization reports 30.06 (4028328c9f52dc4001a03d89e5424a2b) and 30.09 (4028328da17e515f01a1ac2e3b1f0547 is the fund one; realization 30.09 = 4028328da17e515f01a1ac2c4eea04e7, table p. 5).
- Frozen run, one time: **15/71 = 21.1%**, 0 wrong, 0 advice violations (`eval/results/heldout_citas.md`, MLflow tag heldout, files param = the three CITAS files).
  - Realization: 15/15 (100%).
  - FTR: CRASH, 0/40: the model returned the historical columns with date headers ("31.12.2023") and `_year` raises. Same class as ISVEA "Uç Değer" and ALBTN "Baz Yıl" (header column that is not a forecast year), now the 3rd IPO.
  - Fund: CRASH, 0/16: an unused usage row prints "-" and `parse_tr_number("- ")` raises. 1st IPO. Also: plan shares/usage on p. 4 but income on p. 3 (like ALBTN limit #4: 2nd IPO).
- Finder worked on CITAS (page 41 first) but failed on ALBTN.
- Pending decision (Berke): fix the header-column class (3 IPOs) and the income-on-another-page class (2 IPOs); leave the "-" cell for now (1 IPO).

## Fixes after the CITAS test (2026-12-07): header columns and income page
- [x] Header columns: `_year` now skips year-end dates such as "31.12.2023" (actuals) but keeps a dated header with a projection marker ("31.12.2027T") as a forecast year; together with the no-digit rule ("Baz Yıl", "Uç Değer") the "header column that is not a forecast year" class is closed (3 IPOs).
- [x] Income on another page: new `extract_income_page` (reuses the plan prompt, ignores plan rows, reports `income_not_found`); manifest key `income_page`; gold key `income_sayfa`; `extract_to_db` and `run_eval` use it. Verified on CITAS p. 3 (net 2.141.353.500) and ALBTN p. 5.
- Re-run after the fixes (NOT clean any more, both IPOs were seen): ALBTN FTR 42/42, CITAS FTR 40/40, CITAS realization 15/15; overall held-out 97/161 = 60.2% (`eval/results/heldout_after_header_and_income_fix.md`). Dev set: 387/393 = 98.5%, 0 wrong (no regression; the one extra miss is the usual percent-row variation).
- Still failing (kept as known limits, not fixed):
  1. CITAS fund: a "-" cell (nothing used) crashes the number parser (1 IPO).
  2. ALBTN fund: the document prints the net amount with a typo ("1.768.648,994,41") in one sentence; the model sometimes copies it (crash, a retry usually fixes it) and the validator reports the document's own inconsistencies (kalan -59.596.100,56 vs 59.593.100,56 in its footnote, rows sum off by 3.000).
  3. ALBTN realization: unsigned "%" column (1 IPO).
- Database now also holds CITAS (and ALBTN again): 15 documents.
- Next clean number needs a 6th IPO never used for tuning.

## Izahname (prospectus) offering summary
- [x] Schema `HalkaArzYapisi` / `IzahnameOzeti` (share counts, free float before/after, company cost, income, use-of-proceeds plan); reuses `FonGeliri` and `FonKullanimPlani`. No new DB tables yet.
- [x] `extract/izahname.py` (page by page, merge: first page that states an item wins), prompt `izahname_ozet.v1`, checks in `validate/izahname_checks.py` (shares add up, gross - company cost = net, plan ranges can reach 100).
- [x] CITAS (izahname = one 247-page text PDF, attachment 4028328c9f52dc40019fd7eb4af2321e, notification 1644757): summary on pages 34-36 ("E-HALKA ARZ"). First real run: all items found, 0 problems, 4 plan rows.
- Finding: the izahname does NOT state the offer price per share (it is set later with the FTR); price is not extracted from here.
- [ ] Gold file for CITAS (human check by Berke), run on a second, unseen IPO for a held-out number, find the summary pages automatically (finder), store in DB (`kind='izahname'`), `ipos.json` entry.

### Second izahname: ALBTN (held-out, never tuned)
- ALBTN izahname = 5 KAP parts (notifications 1634722-1634726); part 1 = attachment 4028328c9f52dc3f019f71757a0a15d4, 100 pages, SCANNED (1 text page). Summary on pages 28-30 (two-column table layout, E.1-E.3). OCR text of those pages is too garbled (plan table unreadable), so the extractor got a vision path: `extract_summary(images=...)`, quote-on-page check skipped, number-in-quote and the sums kept. Prompt v2 (quote at most 150 chars: the first run crashed on a 200+ char quote).
- Result, first run with no tuning for this document: 8 of 8 values + 4 of 4 plan rows read correctly and 0 problems (checked by Claude against page images 29-30; not yet checked by Berke): shares 49.000.000 + 21.000.000 = 70.000.000, free float after 28,00%, company cost 131.207.606, gross 1.891.400.000, net 1.760.192.394, plan 10/60/20/10. Free float "before" is not stated in this document (correctly null).
- Gap found: this izahname states the offer price ("38,60 TL" p. 30); CITAS' does not. The schema has no price field yet. Only 1 IPO shows it, so by the stopping rule it waits unless a second one needs it (adding an optional field is not a fix of a failure; Berke decides).
- Not a scored number: no gold file exists yet for either izahname, so "8/8" is a manual check on 1 document, not an accuracy figure.

### Price field + robustness (izahname)
- [x] Optional `fiyat` in `HalkaArzYapisi` (price of one share, only if stated), prompt v3 ("satış fiyatı" only; the first run took "Pay Başına Maliyet 2,7" as the price and the new Python check `price_mismatch` caught it: price x capital-increase shares must equal the company's gross income).
- [x] ALBTN 3 runs in a row: price 38,60 TL (p. 30), 0 problems. CITAS: price null (not stated), 0 problems.
- [x] Crash fix: the model sometimes returns a quote over 200 chars and the schema rejected it (twice in a row even after retries). Now `OzetDegerCikti` accepts up to 600 chars and Python cuts a 200-char window around the number (`fit_quote`, still an exact piece of the page). Also: a schema error is retried at most 2 times in `extract_summary`.

### Izahname in the database
- [x] `save_izahname` / `load_izahname` in `store/repo.py`: record kinds `izahname_yapi`, `izahname_gelir`, `izahname_plan` in the existing record/value tables (no new table, no migration). Exact round trip incl. missing optional values; a re-run replaces rows.
- [x] `extract_to_db.py` has an `izahname` step (optional entry in `ipos.json`: id, pages, scanned). ALBTN (scanned, vision) and CITAS (text) are stored, both `dogrulandi` (CITAS needed 1 retry). 17 documents in the DB now.
- [ ] The Markdown summary (`analysis/summary.py`) does not show the izahname yet (it is Turkish product text; to do with the plan-vs-usage comparison).

### Plan vs usage (prospectus plan against fund report) and a third izahname (HRKET)
- [x] `analysis/izahname.py`: usage against the prospectus ranges, plan ranges that differ between the two documents, expected net vs net stated in the fund report. New summary section with sources. 372 tests.
- [x] First real comparison (HRKET, only IPO with a stored izahname and a complete fund report): the three usage rows are inside the prospectus ranges (%55,0 / %22,5 / %22,5) and the net income in the fund report is 7.048.090 TL (%0,5) higher than the prospectus expected.
- HRKET izahname = attachment 4028328d8f3f7793018f63519d817521, scanned, 51 pages (part 1), summary on pages 29-32 (found with local OCR keywords).
- Finding 1, a fabricated quote: for the HRKET shareholder sale the document lists six sellers and never prints the total; the model returned 4.800.000 (the sum) with an invented quote ("toplam 4.800.000 TL nominal değerli 4.800.000 adet"). Scanned pages had no quote check at all, so it passed. Fix: for scanned documents Tesseract's text is a second witness (`ocr_problems`): every long number (4+ digits) must appear in the OCR text of one of the summary pages. Prompt v4 also says never to add parts up. The model still adds them, so HRKET stays `elle_bakilacak` (the check works, the extraction is a known limit).
- Finding 2, the guard's cost: ALBTN's company cost 131.207.606 is only in a table that OCR garbles, so it is flagged (false alarm) and ALBTN's izahname is now `elle_bakilacak` although checked correct by eye. Safe direction, accepted.
- Finding 3, ambiguous ratios: HRKET prints separate free-float ratios for the capital increase (%20 -> %16,6) and for the shareholder sale (%5 -> %4,2); the schema has one ratio and the model took the capital-increase one. Limit (1 IPO); schema would need two ratios.
- Finding 4, Gemini `RECITATION`: the model refuses (empty answer) when asked to copy long sentences. Prompt v4: quotes at most 80 chars. An empty answer is now a retryable error (`EmptyAnswerError`).
- Process notes: `--force` re-ran every kind of an IPO, so `extract_to_db.py` now has `--kinds`. Free-tier 429 limits hit during re-runs (per minute); no billing.
- DB: izahname documents: CITAS `dogrulandi`, HRKET and ALBTN `elle_bakilacak` (one `number_not_in_ocr` each). The summary shows a caution line in the izahname section when the izahname did not pass its checks.

## Izahname gold files (dev set)
- `eval/gold/izahname_{citas,albtn,hrket}.json`: drafted by Claude from the documents, NOT from extractor output; Berke should hand-check them.
- Scoring got an `absent` list: values the document does not state. If the extractor returns a value for one of them it counts as wrong.
- Results (gemini-3.5-flash-lite): CITAS 17/17, ALBTN 13/13, HRKET 11/15 (4 wrong = known limits: shareholder-sale total, company cost, separate free-float ratios). Overall 41/45 = 91%, 0 advice violations.
- Caveat: this is a dev set (prompt and extractor were tuned on these three IPOs), not a held-out number.
- A first ALBTN run showed 0 tokens / 12 missing (call never reached the model, cause not found); a re-run was clean. Watch for it.
- Retry list now includes `httpx.TransportError` (dropped connections on the free tier).
- Open: hand-check gold files, held-out izahname (new IPO), automatic page finder for the summary pages.
