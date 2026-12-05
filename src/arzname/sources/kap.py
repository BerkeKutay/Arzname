"""Download PDFs from KAP into a local cache (data/raw/).

Rules (see CLAUDE.md section 2): be gentle with KAP. Wait between requests,
cache every file on disk, and never download the same document twice.

The URL patterns below are unofficial and can change, so all KAP access
stays in this one module.
"""

import logging
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Literal

import httpx

logger = logging.getLogger(__name__)

BASE_URL = "https://www.kap.org.tr"
USER_AGENT = "arzname-research/0.1"

Kind = Literal["notification", "attachment"]

_URL_PATHS: dict[Kind, str] = {
    "notification": "/tr/api/BildirimPdf/{kap_id}",
    "attachment": "/tr/api/file/download/{kap_id}",
}

# KAP sends attachments inside a Java-serialized byte[]: a short header, then the raw
# file bytes. The header starts with these magic bytes and is far shorter than 64 bytes.
_JAVA_SERIALIZATION_MAGIC = b"\xac\xed\x00\x05"
_MAX_WRAPPER_BYTES = 64

# KAP ids are numbers (1285240) or hex strings (4028328c...). Nothing else.
_SAFE_ID = re.compile(r"[0-9A-Za-z]+", re.ASCII)


class KapDownloader:
    def __init__(
        self,
        cache_dir: Path = Path("data/raw"),
        min_interval: float = 3.0,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._cache_dir = cache_dir
        self._min_interval = min_interval
        self._client = client or httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=60.0, follow_redirects=True
        )
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None

    def download_pdf(self, kind: Kind, kap_id: str) -> Path:
        """Return the local path of a KAP PDF, downloading it only if not cached."""
        if not _SAFE_ID.fullmatch(kap_id):
            raise ValueError(f"Unsafe KAP id: {kap_id!r}")

        path = self._cache_dir / kind / f"{kap_id}.pdf"
        if path.exists():
            logger.info("Cache hit: %s %s", kind, kap_id)
            return path

        self._wait_for_turn()
        url = BASE_URL + _URL_PATHS[kind].format(kap_id=kap_id)
        logger.info("Downloading: %s %s", kind, kap_id)
        response = self._client.get(url)
        self._last_request = self._clock()
        response.raise_for_status()

        try:
            pdf_bytes = _unwrap_pdf(response.content)
        except ValueError as error:
            raise ValueError(f"Response for {kind} {kap_id} is not a PDF") from error

        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".pdf.part")
        tmp_path.write_bytes(pdf_bytes)
        tmp_path.rename(path)  # only a complete file ever gets the final name
        return path

    def _wait_for_turn(self) -> None:
        if self._last_request is None:
            return
        elapsed = self._clock() - self._last_request
        if elapsed < self._min_interval:
            self._sleep(self._min_interval - elapsed)


def _unwrap_pdf(content: bytes) -> bytes:
    """Return the PDF bytes, removing KAP's Java wrapper if there is one."""
    if content.startswith(b"%PDF"):
        return content
    if content.startswith(_JAVA_SERIALIZATION_MAGIC):
        start = content.find(b"%PDF", 0, _MAX_WRAPPER_BYTES)
        if start != -1:
            return content[start:]
    raise ValueError("Content is not a PDF")
