# LLM usage rules

_CLAUDE.md section 07_

## Summary

Log every call (model, prompt version, tokens, cost, time, document id). Prompts live in prompts/ as versioned files. Outputs are always structured JSON checked by Pydantic. Keep a single Haiku request under 100k tokens. Find relevant pages first, then send only those. Monthly budget about 10 USD; ask before any run that may cost more than 1 USD.

## Berke's notes

<!-- Your space. Claude does not edit this part. -->


## What we learned

<!-- Claude adds things here while we work. -->

