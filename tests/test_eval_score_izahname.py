# --- izahname answer keys -------------------------------------------------------------


def test_izahname_gold_files_load_and_count_absent_keys() -> None:
    from pathlib import Path

    from arzname.evaluation.score import load_gold

    hrket = load_gold(Path("eval/gold/izahname_hrket.json"))
    citas = load_gold(Path("eval/gold/izahname_citas.json"))
    assert hrket.kind == "izahname" and hrket.pages == (29, 30, 31, 32)
    assert "yapi|ortak_satisi" in hrket.absent and "yapi|ortak_satisi" not in hrket.values
    assert citas.values["yapi|toplam"].deger == 36_500_000
    assert citas.values["plan|yurt içi yeni depo yatırımları|ust"].deger == 20


def test_a_value_for_an_absent_key_is_wrong_and_no_value_is_correct() -> None:
    from decimal import Decimal

    from arzname.evaluation.score import Cell, score

    gold = {"a": Cell(Decimal(1), "bir", "adet")}
    got = {"a": Cell(Decimal(1), "bir", "adet"), "b": Cell(Decimal(5), "bir", "adet")}
    result = score(gold, got, absent=["b", "c"])
    assert result.total == 3
    assert sorted(result.correct) == ["a", "c"]
    assert [key for key, _, _ in result.wrong] == ["b"]
    assert result.extra == []
