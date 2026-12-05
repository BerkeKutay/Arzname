# Current status

_CLAUDE.md section 12_

## Summary

Phase 0, week 1. Tasks: repo skeleton, config.py, parse_tr_number with tests, KAP downloader, pick a sample IPO and download its documents, PDF parser, first Pydantic schemas. Open questions: KAP REST API access and price, KAP terms for automatic download, which IPO is the first example.

## Berke's notes

<!-- Your space. Claude does not edit this part. -->


## What we learned

<!-- Claude adds things here while we work. -->

- Done: repo skeleton, tool settings (ruff, pytest, mypy), `.env.example`, `.gitignore`, `config.py` with tests, `utils/numbers.py` (`parse_tr_number`) with tests.
- Still open in Week 1: `sources/kap.py`, choose the first example IPO and download its documents, `parse/pdf.py`, first Pydantic schemas in `schemas/`.
- Decisions: package name is `arzname`; chat and notes in English, product text and CLAUDE.md in Turkish; repo is public for now; the prepaid credit balance is our budget limit (see `notes/todo.md`).


