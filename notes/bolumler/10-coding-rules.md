# Coding rules

_CLAUDE.md section 10_

## Summary

Code, variables and functions in English; domain terms may stay Turkish; user-facing text in Turkish. Small focused functions, side effects (network, disk, LLM) separated from pure functions. Mock network and LLM in tests. Use logging, not print. Small clear commits. Working style: plan first, ask when unsure, ask before new dependencies/tables/schema changes, explain design decisions.

## Berke's notes

<!-- Your space. Claude does not edit this part. -->


## What we learned

<!-- Claude adds things here while we work. -->

- **TDD (test-driven development):** write the tests first and see them fail (red), then write the smallest code that makes them pass (green). Used for `parse_tr_number`.
- **`pytest.mark.parametrize`:** runs one test function with many (input, expected) pairs. Each pair is reported as its own test.
- **`pytest.raises(ValueError)`:** the test passes only if the code raises that error. We use it to prove "refuse to guess".
- **`monkeypatch`:** changes environment variables for one test only, so tests do not depend on your real `.env`.
- **`Decimal`, not `float`:** floats have rounding errors (`0.1 + 0.2 != 0.3`). Build a Decimal from a string, `Decimal("1093.8")`, never from a float.
- **Regex:** one strict pattern that lists exactly what is allowed is safer than many "if" rules. Use `fullmatch` so the whole text must fit. `re.ASCII` keeps `\d` to 0-9.
- **`# type: ignore[call-arg]`:** tells mypy to skip one specific error on one line. Always give the error code, so other errors are not hidden.


