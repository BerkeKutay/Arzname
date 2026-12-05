# Architecture

_CLAUDE.md section 05_

## Summary

A fixed pipeline, no agents: source (KAP) -> collector -> parser -> store -> extractor (LLM) -> validator -> dataset -> analysis. Each document has a status (new, downloaded, parsed, extracted, validated, needs_manual_review) so a crash can resume. Sources and LLM providers sit behind interfaces so they can be swapped (site -> official API, Claude -> Gemini).

## Berke's notes

<!-- Your space. Claude does not edit this part. -->


## What we learned

<!-- Claude adds things here while we work. -->

- Built so far: `config.py`, `utils/numbers.py`, `sources/kap.py` (download, cache, rate limit, attachment list), `parse/pdf.py` (PDF -> page-numbered JSON), `schemas/common.py`.
- Side effects (network, disk) are separated from pure functions, and tests use fakes instead of the real network: `httpx.MockTransport`, fake `sleep` and `clock` passed as parameters (dependency injection).
- Files are written atomically (`.part` file, then rename) so a crash never leaves a half-written PDF that looks complete. KAP ids are checked against a whitelist (letters and digits only) so an id can never become a path like `../x`.
- We cache the notification HTML before parsing it, so if KAP changes its layout we fix the parser without downloading again.

