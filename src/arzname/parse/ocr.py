"""OCR for scanned pages, with a disk cache.

Tesseract reads words well but damages table numbers (see notes/hatalar.md), so this text
is only used to FIND pages. The numbers are read from the page image by a vision model.
Each page is recognised once: the text is cached in a file, like the KAP downloads.
"""

import logging
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

from arzname.parse.pdf import render_page_png

logger = logging.getLogger(__name__)

# (pdf, 1-based page) -> recognised text. Tests pass a fake instead of Tesseract.
OcrRunner = Callable[[Path, int], str]

_PAGE_FILE = re.compile(r"page_(\d+)\.txt")


def page_file(cache_dir: Path, page: int) -> Path:
    return cache_dir / f"page_{page:03d}.txt"


def tesseract_runner(tessdata_dir: Path, dpi: int = 200) -> OcrRunner:
    """Build a runner that draws the page and pipes the PNG into the `tesseract` program."""

    def run(pdf: Path, page: int) -> str:
        result = subprocess.run(  # noqa: S603 - fixed program, no shell, no user text
            [
                "tesseract",
                "stdin",
                "stdout",
                "--tessdata-dir",
                str(tessdata_dir),
                "-l",
                "tur",
                "--psm",
                "6",
            ],  # fmt: skip
            input=render_page_png(pdf, page, dpi=dpi),
            capture_output=True,
            check=True,
        )
        return result.stdout.decode("utf-8")

    return run


def ocr_page(pdf: Path, page: int, cache_dir: Path, runner: OcrRunner) -> str:
    """Text of one page. Runs OCR only if the page is not in the cache yet."""
    if page < 1:
        raise ValueError("Page numbers start at 1")
    cached = page_file(cache_dir, page)
    if cached.is_file():
        return cached.read_text(encoding="utf-8")
    text = runner(pdf, page)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached.write_text(text, encoding="utf-8")
    logger.info("OCR %s page %d: %d characters", pdf.name, page, len(text))
    return text


def read_cached_pages(cache_dir: Path) -> dict[int, str]:
    """All pages that are already in the cache (page number -> text)."""
    if not cache_dir.is_dir():
        return {}
    pages: dict[int, str] = {}
    for file in cache_dir.iterdir():
        match = _PAGE_FILE.fullmatch(file.name)
        if match:
            pages[int(match.group(1))] = file.read_text(encoding="utf-8")
    return dict(sorted(pages.items()))
