from pathlib import Path

import pytest

from arzname.parse.ocr import ocr_page, page_file, read_cached_pages


class FakeOcr:
    """Stands in for Tesseract: returns fixed text and counts the calls."""

    def __init__(self, text: str = "recognised text") -> None:
        self.text = text
        self.calls: list[int] = []

    def __call__(self, pdf: Path, page: int) -> str:
        self.calls.append(page)
        return self.text


def test_page_file_name_is_zero_padded(tmp_path: Path) -> None:
    assert page_file(tmp_path, 7) == tmp_path / "page_007.txt"


def test_first_call_runs_ocr_and_writes_the_cache(tmp_path: Path) -> None:
    fake = FakeOcr("hello")
    assert ocr_page(Path("x.pdf"), 3, tmp_path, fake) == "hello"
    assert fake.calls == [3]
    assert page_file(tmp_path, 3).read_text(encoding="utf-8") == "hello"


def test_second_call_reads_the_cache_and_does_not_run_ocr_again(tmp_path: Path) -> None:
    fake = FakeOcr("hello")
    ocr_page(Path("x.pdf"), 3, tmp_path, fake)
    assert ocr_page(Path("x.pdf"), 3, tmp_path, fake) == "hello"
    assert fake.calls == [3]


def test_page_numbers_start_at_one(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        ocr_page(Path("x.pdf"), 0, tmp_path, FakeOcr())


def test_read_cached_pages_returns_page_number_to_text(tmp_path: Path) -> None:
    page_file(tmp_path, 2).write_text("two", encoding="utf-8")
    page_file(tmp_path, 10).write_text("ten", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not a page", encoding="utf-8")
    assert read_cached_pages(tmp_path) == {2: "two", 10: "ten"}


def test_read_cached_pages_of_a_missing_folder_is_empty(tmp_path: Path) -> None:
    assert read_cached_pages(tmp_path / "nope") == {}
