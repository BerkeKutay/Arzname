from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from arzname.extract.izahname import build_summary, extract_summary, fit_quote
from arzname.llm.client import ProviderResponse
from arzname.schemas.cikti import OzetDegerCikti, OzetSayfasiCikti, PlanSatiriCikti

DOC = "4028328c9f52dc40019fd7eb4af2321e"
PROMPTS_DIR = Path(__file__).parent.parent / "prompts"

P34 = (
    "Şirket’in sermaye artırımı ile gerçekleşecek halka arzdan toplam 2.211.000.000 TL brüt, "
    "2.095.446.697 TL net gelir elde etmesi beklenmektedir. "
    "Toplam Maliyet (TL) 115.553.303 15.576.665 131.129.968"
)
P35 = (
    "toplam 36.500.000 TL nominal değerli 36.500.000 adet pay. "
    "artırılacak 30.000.000 TL nominal değerli 30.000.000 adet pay ve "
    "6.500.000 TL nominal değerli 6.500.000 adet pay. "
    "İşletme Sermayesinin Güçlendirilmesi 30 – 40 Yeni Depo 60 – 60"
)


def item(text: str, quote: str) -> OzetDegerCikti:
    return OzetDegerCikti(metin=text, alinti=quote)


def page34() -> OzetSayfasiCikti:
    return OzetSayfasiCikti(
        birim_metni="TL",
        sermaye_artirimi_adet=None,
        ortak_satisi_adet=None,
        toplam_adet=None,
        halka_aciklik_oncesi=None,
        halka_aciklik_sonrasi=None,
        brut_gelir=item("2.211.000.000", "toplam 2.211.000.000 TL brüt"),
        net_gelir=item("2.095.446.697", "2.095.446.697 TL net gelir"),
        sirket_maliyeti=item("115.553.303", "Toplam Maliyet (TL) 115.553.303 15.576.665"),
        fiyat=None,
        plan_satirlari=[],
    )


def page35(total: str = "36.500.000") -> OzetSayfasiCikti:
    return OzetSayfasiCikti(
        birim_metni="TL",
        sermaye_artirimi_adet=item("30.000.000", "30.000.000 TL nominal değerli 30.000.000 adet"),
        ortak_satisi_adet=item("6.500.000", "6.500.000 TL nominal değerli 6.500.000 adet"),
        toplam_adet=item(total, f"toplam {total} TL nominal değerli {total} adet"),
        halka_aciklik_oncesi=None,
        halka_aciklik_sonrasi=None,
        brut_gelir=None,
        net_gelir=None,
        sirket_maliyeti=None,
        fiyat=None,
        plan_satirlari=[
            PlanSatiriCikti(
                amac="İşletme Sermayesinin Güçlendirilmesi",
                oran="30 – 40",
                alinti="İşletme Sermayesinin Güçlendirilmesi 30 – 40",
            ),
            PlanSatiriCikti(amac="Yeni Depo", oran="60 – 60", alinti="Yeni Depo 60 – 60"),
        ],
    )


class PerPageProvider:
    """Answers the page it is shown: it finds the page by a marker inside the prompt."""

    name = "fake"

    def __init__(self, answers: dict[str, OzetSayfasiCikti]) -> None:
        self.answers = answers

    def complete[T: BaseModel](
        self, prompt: str, schema: type[T], model: str, images: Sequence[bytes] = ()
    ) -> ProviderResponse[T]:
        answer = next(a for marker, a in self.answers.items() if marker in prompt)
        return ProviderResponse(
            parsed=schema.model_validate(answer.model_dump()), input_tokens=10, output_tokens=5
        )


def run(tmp_path: Path, total: str = "36.500.000"):
    provider = PerPageProvider({"toplam 2.211": page34(), "6.500.000 TL nominal": page35(total)})
    return extract_summary(
        provider=provider,
        model="m",
        pages={34: P34, 35: P35},
        belge_id=DOC,
        log_path=tmp_path / "log.jsonl",
        prices={},
        prompts_dir=PROMPTS_DIR,
        now=lambda: datetime(2026, 12, 7, tzinfo=UTC),
    )


def test_summary_merges_pages_and_keeps_each_source_page(tmp_path: Path) -> None:
    result = run(tmp_path)
    assert result.problems == []
    s = result.summary
    assert s is not None
    assert s.yapi.toplam.deger == 36_500_000 and s.yapi.toplam.kaynak.sayfa == 35
    assert s.gelir is not None and s.gelir.net.kaynak.sayfa == 34
    assert s.yapi.sirket_maliyeti is not None and s.yapi.sirket_maliyeti.deger == 115_553_303
    assert [p.amac for p in s.plan] == ["İşletme Sermayesinin Güçlendirilmesi", "Yeni Depo"]


def test_share_counts_that_do_not_add_up_are_reported(tmp_path: Path) -> None:
    result = run(tmp_path, total="36.000.000")
    assert any(p.code == "share_count_mismatch" for p in result.problems)


def test_missing_share_counts_give_no_summary() -> None:
    assert build_summary([(34, page34())], DOC) is None


def test_net_must_equal_gross_minus_company_cost(tmp_path: Path) -> None:
    wrong = page34().model_copy(
        update={"net_gelir": item("2.095.446.000", "2.095.446.697 TL net gelir")}
    )
    summary = build_summary([(34, wrong), (35, page35())], DOC)
    assert summary is not None and summary.gelir is not None
    from arzname.validate.izahname_checks import summary_problems

    codes = {p.code for p in summary_problems(summary, {34: P34, 35: P35})}
    assert "net_mismatch" in codes


def test_price_times_capital_increase_shares_must_equal_gross() -> None:
    from arzname.validate.izahname_checks import summary_problems

    price = item("73,70", "satış fiyatı 73,70 TL")
    ok = build_summary([(34, page34()), (35, page35().model_copy(update={"fiyat": price}))], DOC)
    assert ok is not None and ok.yapi.fiyat is not None
    pages = {34: P34, 35: P35 + " satış fiyatı 73,70 TL"}
    assert "price_mismatch" not in {p.code for p in summary_problems(ok, pages)}

    bad = item("70,00", "satış fiyatı 70,00 TL")
    wrong = build_summary([(34, page34()), (35, page35().model_copy(update={"fiyat": bad}))], DOC)
    assert wrong is not None
    assert "price_mismatch" in {p.code for p in summary_problems(wrong, pages)}


def test_a_schema_error_is_retried_then_raised(tmp_path: Path) -> None:
    import pytest
    from pydantic import ValidationError

    class Flaky:
        name = "fake"

        def __init__(self, failures: int) -> None:
            self.calls = 0
            self.failures = failures

        def complete[T: BaseModel](
            self, prompt: str, schema: type[T], model: str, images: Sequence[bytes] = ()
        ) -> ProviderResponse[T]:
            self.calls += 1
            if self.calls <= self.failures:
                schema.model_validate({})  # raises ValidationError
            parsed = schema.model_validate(page35().model_dump())
            return ProviderResponse(parsed=parsed, input_tokens=1, output_tokens=1)

    def run_with(provider: Flaky) -> None:
        extract_summary(
            provider=provider,
            model="m",
            pages={35: P35},
            belge_id=DOC,
            log_path=tmp_path / "log.jsonl",
            prices={},
            prompts_dir=PROMPTS_DIR,
        )

    ok = Flaky(failures=2)
    run_with(ok)
    assert ok.calls == 3
    with pytest.raises(ValidationError):
        run_with(Flaky(failures=3))


def test_fit_quote_keeps_the_number_and_stays_an_exact_piece() -> None:
    text = "a " * 150 + "49.000.000 adet " + "b " * 150
    cut = fit_quote(text, "49.000.000")
    assert len(cut) <= 200 and "49.000.000" in cut and cut in text
    assert fit_quote("kısa 5 metin", "5") == "kısa 5 metin"


def test_a_long_number_missing_from_the_ocr_text_is_reported() -> None:
    from arzname.validate.izahname_checks import summary_problems

    summary = build_summary([(34, page34()), (35, page35())], DOC)
    assert summary is not None
    ocr = {34: "2.211.000.000 2.095.446.697 115.553.303", 35: "30.000.000 36.500.000"}
    codes = [p.code for p in summary_problems(summary, None, ocr)]
    assert codes == ["number_not_in_ocr"]  # 6.500.000 is nowhere in the OCR text
    ocr[35] += " 6.500.000"
    assert summary_problems(summary, None, ocr) == []
