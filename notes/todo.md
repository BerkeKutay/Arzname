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

