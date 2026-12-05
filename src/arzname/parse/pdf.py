"""Turn a PDF into page-numbered text that we can store as JSON.

Every extracted number must later point to a document and a page (CLAUDE.md
section 2), so we never merge pages: each page keeps its own number.
"""

import logging
from pathlib import Path

import pymupdf
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# A page with fewer visible characters than this has no usable text layer.
# Scanned pages often return only whitespace.
MIN_TEXT_CHARS = 20


class PageText(BaseModel):
    page: int  # 1-based, same as the page number a human sees in a PDF viewer
    text: str
    needs_ocr: bool  # True when the page has (almost) no text: probably a scan


class ParsedDocument(BaseModel):
    source_file: str
    page_count: int
    pages: list[PageText]


def parse_pdf(path: Path) -> ParsedDocument:
    """Extract the text of every page. Pages without a text layer get needs_ocr=True."""
    if not path.is_file():
        raise FileNotFoundError(path)

    try:
        doc = pymupdf.open(path)
    except pymupdf.FileDataError as error:
        raise ValueError(f"Not a readable PDF: {path}") from error

    with doc:
        pages: list[PageText] = []
        for number in range(1, doc.page_count + 1):
            text = doc[number - 1].get_text().strip()
            pages.append(PageText(page=number, text=text, needs_ocr=len(text) < MIN_TEXT_CHARS))

    ocr_pages = sum(p.needs_ocr for p in pages)
    logger.info("Parsed %s: %d pages, %d need OCR", path.name, len(pages), ocr_pages)
    return ParsedDocument(source_file=path.name, page_count=len(pages), pages=pages)


def save_parsed_json(parsed: ParsedDocument, out_path: Path) -> Path:
    """Write the parsed document as UTF-8 JSON. Parent folders are created."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(parsed.model_dump_json(indent=2), encoding="utf-8")
    return out_path


def render_page_png(path: Path, page: int, dpi: int = 200) -> bytes:
    """Draw one page (1-based) as a PNG image. Used for scanned pages that have no text."""
    if not path.is_file():
        raise FileNotFoundError(path)
    with pymupdf.open(path) as doc:
        if not 1 <= page <= doc.page_count:
            raise ValueError(f"Page {page} is outside the document (1 to {doc.page_count})")
        return doc[page - 1].get_pixmap(dpi=dpi).tobytes("png")
