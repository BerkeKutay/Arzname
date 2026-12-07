from decimal import Decimal
from pathlib import Path

import pytest

from arzname.evaluation.score import Cell, load_gold, norm_label, score

GOLD_DIR = Path(__file__).parent.parent / "eval" / "gold"


def cell(n: str, unit: str = "TL", scale: str = "bir") -> Cell:
    return Cell(Decimal(n), scale, unit)


def test_label_normalisation_ignores_case_spacing_and_marks() -> None:
    assert norm_label("Net  Satışlar ** ") == norm_label("NET SATIŞLAR")
    assert norm_label("Şirket’in İşletme") == norm_label("şirket'in işletme")


def test_equal_cells_are_correct() -> None:
    result = score({"a": cell("1")}, {"a": cell("1.0")})
    assert (result.total, len(result.correct), result.accuracy) == (1, 1, 1.0)


def test_wrong_number_unit_or_scale_is_wrong() -> None:
    gold = {"a": cell("1"), "b": cell("2"), "c": cell("3")}
    got = {"a": cell("9"), "b": cell("2", "USD"), "c": cell("3", scale="bin")}
    result = score(gold, got)
    assert sorted(k for k, _, _ in result.wrong) == ["a", "b", "c"]
    assert result.accuracy == 0.0


def test_missing_and_extra_are_reported_separately() -> None:
    result = score({"a": cell("1"), "b": cell("2")}, {"a": cell("1"), "z": cell("5")})
    assert result.missing == ["b"]
    assert result.extra == ["z"]
    assert result.accuracy == 0.5  # extra values do not change the accuracy


def test_empty_gold_gives_no_accuracy_error() -> None:
    assert score({}, {}).accuracy == 1.0


@pytest.mark.parametrize("path", sorted(GOLD_DIR.glob("*.json")), ids=lambda p: p.stem)
def test_every_gold_file_loads_and_has_values(path: Path) -> None:
    gold = load_gold(path)
    assert gold.kind in {"ftr", "realization", "fund", "izahname"}
    assert gold.ipo
    assert len(gold.values) >= 5
