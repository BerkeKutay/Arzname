"""Record every LLM call (CLAUDE.md section 7): what, which model, how many tokens, what cost.

For now the log is a JSON Lines file: one JSON object per line, easy to append to and
easy to read with a few lines of Python. When the `store/` layer arrives we move it to
the `llm_calls` table.
"""

from decimal import Decimal
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, Field

_MILLION = Decimal(1_000_000)


class ModelPrice(BaseModel):
    """Price in USD per one million tokens."""

    input_per_million: Decimal
    output_per_million: Decimal


class CallRecord(BaseModel):
    timestamp: AwareDatetime  # always with a timezone, so logs from any machine compare
    provider: str
    model: str
    prompt_file: str  # file name with its version, e.g. gerceklesme.v1.md
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cost_usd: Decimal | None  # None when we do not know the price of the model
    duration_seconds: float = Field(ge=0)
    document_id: str | None


def estimate_cost(
    model: str, input_tokens: int, output_tokens: int, prices: dict[str, ModelPrice]
) -> Decimal | None:
    """Estimated cost in USD, or None if the model has no known price (we never guess)."""
    price = prices.get(model)
    if price is None:
        return None
    return (
        Decimal(input_tokens) * price.input_per_million
        + Decimal(output_tokens) * price.output_per_million
    ) / _MILLION


def append_call(record: CallRecord, path: Path) -> None:
    """Add one line to the log file. Parent folders are created."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(record.model_dump_json() + "\n")


def read_calls(path: Path) -> list[CallRecord]:
    """Read the whole log. A missing file means no calls yet."""
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [CallRecord.model_validate_json(line) for line in lines if line.strip()]
