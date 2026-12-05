# To-do list (do it when the time comes)

## Budget and cost control

Goal: keep the total cost as low as possible (CLAUDE.md §7 says about 10 USD per month at most).

- [ ] **Anthropic spend limit** - before the first real API call, set a monthly limit in the Anthropic Console (Settings -> Limits). Also do not enable auto-reload of credits.
- [ ] **Use a small prepaid balance** - put only a few USD in the account, so a bug cannot cost more.
- [ ] **Free GPU for embeddings** - run `BAAI/bge-m3` on Google Colab (free GPU) when we need to embed many pages, then save the vectors to disk. Compare with running it on the M1 first; for one IPO the M1 is probably enough.
- [ ] **Try the Gemini free tier** - check the free limits of Gemini Flash / Flash-Lite for extraction, as the cheap alternative to Claude. Compare accuracy, time and cost on the same document (Phase 1 task).
- [ ] **Cost log first** - build the `llm_calls` table (CLAUDE.md §7) before any big run, so we always see what we spent.
- [ ] **Cache every LLM result** - never send the same page twice. Store the answer by (document id, page, prompt version).
- [ ] **Use Batch API for big jobs** - eval runs and the first scan of old IPOs (cheaper, not urgent).

## Other open items

- [ ] Ask KAP (kapdestek@mkk.com.tr) about REST API access and price.
- [ ] Read KAP terms of use about automatic download.
- [ ] Choose the first example IPO.
- [ ] Decide later: repo public or private (currently public).
