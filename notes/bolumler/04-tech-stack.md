# Tech stack

_CLAUDE.md section 04_

## Summary

Python 3.12 with type hints, uv for packages, ruff + mypy + pytest for quality, httpx for HTTP, PyMuPDF/pdfplumber for PDFs, SQLite + SQLAlchemy 2 + Alembic for the database, Pydantic v2 for schemas, bge-m3 + Chroma for search, Claude Haiku/Sonnet (or Gemini) for extraction, MLflow for tracking. Ask before adding any new dependency.

## Berke's notes

<!-- Your space. Claude does not edit this part. -->


## What we learned

<!-- Claude adds things here while we work. -->

- **Virtual environment (venv):** a private folder (`.venv/`) with its own Python and packages, so the project does not mix with the system Python 3.9. `uv` creates it for us.
- **`uv run <command>`:** use it every time you run a command in the project (`uv run pytest`). It makes sure the command uses the project's venv. `uv add` / `uv add --dev` adds a package once and updates `pyproject.toml` and `uv.lock`.
- **`uv.lock`:** pins the exact version of every package, so everyone gets the same setup. We commit it.
- **ruff** = linter + formatter (style problems, real mistakes, import order). **pytest** = runs the tests. **mypy** = checks the type hints.
- **`pydantic-settings`:** reads settings from `.env` / environment variables into a typed class (`config.py`). `SecretStr` hides API keys in logs.


