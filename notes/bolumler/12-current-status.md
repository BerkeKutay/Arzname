# Current status

_CLAUDE.md section 12_

## Summary

Phase 0, week 1. Tasks: repo skeleton, config.py, parse_tr_number with tests, KAP downloader, pick a sample IPO and download its documents, PDF parser, first Pydantic schemas. Open questions: KAP REST API access and price, KAP terms for automatic download, which IPO is the first example.

## Berke's notes

<!-- Your space. Claude does not edit this part. -->


## What we learned

<!-- Claude adds things here while we work. -->

- Week 1 is complete (commit `5229e0b`): repo skeleton, tool settings, `config.py`, `parse_tr_number`, `sources/kap.py` (download + attachment discovery), PDF parser, first schemas (`Kaynak`, `Deger`). 58 tests pass; ruff and mypy are clean.
- First example IPO: HRKET. Its four documents are downloaded locally in `data/raw/` (not in git).
- Decisions: package name is `arzname`; chat and notes in English, product text and CLAUDE.md in Turkish; repo is public for now; the prepaid credit balance is our budget limit (see `notes/todo.md`).
- Still open: KAP terms for automated download, KAP REST API access and price (ask MKK).
- Next: Week 2 (`llm/` provider layer with cost log, extractors, validator, OCR, Haiku vs Sonnet comparison). Before the first real API call: buy only $5 credits, auto-reload off.
