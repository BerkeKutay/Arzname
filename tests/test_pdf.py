from pathlib import Path

import pymupdf
import pytest

from arzname.parse.pdf import ParsedDocument, parse_pdf, render_page_png, save_parsed_json


def make_pdf(path: Path, page_texts: list[str]) -> Path:
    """Build a tiny test PDF. An empty string makes a page with no text at all."""
    doc = pymupdf.open()
    for text in page_texts:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()
    return path


def test_extracts_text_with_one_based_page_numbers(tmp_path: Path) -> None:
    pdf = make_pdf(tmp_path / "a.pdf", ["First page 1.093,8 TL", "Second page 164,19"])
    parsed = parse_pdf(pdf)
    assert parsed.page_count == 2
    assert [p.page for p in parsed.pages] == [1, 2]
    assert "1.093,8" in parsed.pages[0].text
    assert "164,19" in parsed.pages[1].text


def test_page_without_text_is_marked_as_needing_ocr(tmp_path: Path) -> None:
    pdf = make_pdf(tmp_path / "b.pdf", ["Some real text on this page", ""])
    parsed = parse_pdf(pdf)
    assert parsed.pages[0].needs_ocr is False
    assert parsed.pages[1].needs_ocr is True
    assert parsed.pages[1].text == ""


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        parse_pdf(tmp_path / "nope.pdf")


def test_file_that_is_not_a_pdf_raises(tmp_path: Path) -> None:
    fake = tmp_path / "fake.pdf"
    fake.write_text("this is not a pdf")
    with pytest.raises(ValueError):
        parse_pdf(fake)


def test_json_roundtrip(tmp_path: Path) -> None:
    pdf = make_pdf(tmp_path / "c.pdf", ["Hello 1.093,8", ""])
    parsed = parse_pdf(pdf)
    out = save_parsed_json(parsed, tmp_path / "out" / "c.json")
    assert out.exists()
    assert ParsedDocument.model_validate_json(out.read_text(encoding="utf-8")) == parsed


def test_render_page_png_gives_a_png_image(tmp_path: Path) -> None:
    pdf = make_pdf(tmp_path / "d.pdf", ["Page one", "Page two"])
    png = render_page_png(pdf, 2)
    assert png.startswith(b"\x89PNG")


@pytest.mark.parametrize("page", [0, 3])
def test_render_page_png_rejects_pages_outside_the_document(tmp_path: Path, page: int) -> None:
    pdf = make_pdf(tmp_path / "e.pdf", ["Page one", "Page two"])
    with pytest.raises(ValueError):
        render_page_png(pdf, page)
