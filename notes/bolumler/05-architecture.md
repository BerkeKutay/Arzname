# Architecture

_CLAUDE.md section 05_

## Summary

A fixed pipeline, no agents: source (KAP) -> collector -> parser -> store -> extractor (LLM) -> validator -> dataset -> analysis. Each document has a status (new, downloaded, parsed, extracted, validated, needs_manual_review) so a crash can resume. Sources and LLM providers sit behind interfaces so they can be swapped (site -> official API, Claude -> Gemini).

## Berke's notes

<!-- Your space. Claude does not edit this part. -->


## What we learned

<!-- Claude adds things here while we work. -->

