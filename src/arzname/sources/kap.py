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
from dataclasses import dataclass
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

_HTML_URL_PATH = "/tr/Bildirim/{kap_id}"

# A notification page embeds its attachment list as escaped JSON inside a script, e.g.
#   \"attachments\":[{\"objId\":\"4028...\",\"fileName\":\"X.pdf\",\"fileExtension\":\"pdf\"}]
# This is not an official API and it can change. That is why parse_attachments also
# checks the number of attachments that the page itself reports.
_ATTACHMENT = re.compile(
    r'\\"objId\\":\\"([0-9A-Za-z]+)\\",\\"fileName\\":\\"([^"\\]*)\\",'
    r'\\"fileExtension\\":\\"([^"\\]*)\\"'
)
_ATTACHMENT_COUNT = re.compile(r'\\"attachmentCount\\":(\d+)')

# KAP ids are numbers (1285240) or hex strings (4028328c...). Nothing else.
_SAFE_ID = re.compile(r"[0-9A-Za-z]+", re.ASCII)


@dataclass(frozen=True)
class Attachment:
    obj_id: str  # use it with download_pdf("attachment", obj_id)
    file_name: str
    extension: str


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

        url = BASE_URL + _URL_PATHS[kind].format(kap_id=kap_id)
        logger.info("Downloading: %s %s", kind, kap_id)
        response = self._get(url)

        try:
            pdf_bytes = _unwrap_pdf(response.content)
        except ValueError as error:
            raise ValueError(f"Response for {kind} {kap_id} is not a PDF") from error

        _write_atomic(path, pdf_bytes)
        return path

    def list_attachments(self, notification_id: str) -> list[Attachment]:
        """Return the attachments of one KAP notification. The page is cached on disk."""
        if not _SAFE_ID.fullmatch(notification_id):
            raise ValueError(f"Unsafe KAP id: {notification_id!r}")

        path = self._cache_dir / "notification_html" / f"{notification_id}.html"
        if path.exists():
            logger.info("Cache hit: notification page %s", notification_id)
            return parse_attachments(path.read_text(encoding="utf-8"))

        url = BASE_URL + _HTML_URL_PATH.format(kap_id=notification_id)
        logger.info("Downloading: notification page %s", notification_id)
        response = self._get(url)
        # Cache first, parse second: if KAP changes its layout and parsing fails,
        # fixing the parser must not need a second download.
        _write_atomic(path, response.content)
        return parse_attachments(response.text)

    def _get(self, url: str) -> httpx.Response:
        self._wait_for_turn()
        response = self._client.get(url)
        self._last_request = self._clock()
        response.raise_for_status()
        return response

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


def parse_attachments(html: str) -> list[Attachment]:
    """Extract the attachment list from the HTML of a KAP notification page."""
    count_match = _ATTACHMENT_COUNT.search(html)
    if count_match is None:
        raise ValueError("Unknown KAP page structure: attachmentCount not found")

    found = [Attachment(*match) for match in _ATTACHMENT.findall(html)]
    attachments = list(dict.fromkeys(found))  # remove duplicates, keep the order

    expected = int(count_match.group(1))
    if len(attachments) != expected:
        raise ValueError(
            f"KAP page reports {expected} attachments but {len(attachments)} were found"
        )
    return attachments


def _write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".part")
    tmp_path.write_bytes(data)
    tmp_path.rename(path)  # only a complete file ever gets the final name
