from pathlib import Path

import httpx
import pytest

from arzname.sources.kap import KapDownloader

FAKE_PDF = b"%PDF-1.4 fake test document"
# KAP sends attachments inside a Java-serialized byte[]: this header, then the PDF bytes.
JAVA_HEADER = bytes.fromhex("aced0005757200025b42acf317f8060854e0020000787000000020")


class Recorder:
    """Fake network and fake time, so tests never touch the real KAP."""

    def __init__(self, body: bytes = FAKE_PDF, status: int = 200) -> None:
        self.body = body
        self.status = status
        self.urls: list[str] = []
        self.sleeps: list[float] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.urls.append(str(request.url))
        return httpx.Response(self.status, content=self.body)

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)


def make_downloader(tmp_path: Path, rec: Recorder) -> KapDownloader:
    client = httpx.Client(transport=httpx.MockTransport(rec.handler))
    return KapDownloader(
        cache_dir=tmp_path,
        min_interval=3.0,
        client=client,
        sleep=rec.sleep,
        clock=lambda: 100.0,  # time never moves, so every second request must wait
    )


def test_downloads_and_saves_notification(tmp_path: Path) -> None:
    rec = Recorder()
    path = make_downloader(tmp_path, rec).download_pdf("notification", "1285240")
    assert path == tmp_path / "notification" / "1285240.pdf"
    assert path.read_bytes() == FAKE_PDF
    assert rec.urls == ["https://www.kap.org.tr/tr/api/BildirimPdf/1285240"]


def test_downloads_attachment_with_correct_url(tmp_path: Path) -> None:
    rec = Recorder()
    make_downloader(tmp_path, rec).download_pdf("attachment", "4028328c9e276fa9019e602ca66236c1")
    assert rec.urls == [
        "https://www.kap.org.tr/tr/api/file/download/4028328c9e276fa9019e602ca66236c1"
    ]


def test_second_call_uses_cache_without_request(tmp_path: Path) -> None:
    rec = Recorder()
    downloader = make_downloader(tmp_path, rec)
    first = downloader.download_pdf("notification", "1285240")
    second = downloader.download_pdf("notification", "1285240")
    assert first == second
    assert len(rec.urls) == 1


def test_waits_between_requests(tmp_path: Path) -> None:
    rec = Recorder()
    downloader = make_downloader(tmp_path, rec)
    downloader.download_pdf("notification", "1")
    assert rec.sleeps == []  # first request: no waiting
    downloader.download_pdf("notification", "2")
    assert rec.sleeps == [3.0]  # second request: waits the full interval


def test_rejects_response_that_is_not_a_pdf(tmp_path: Path) -> None:
    rec = Recorder(body=b"<html>error page</html>")
    with pytest.raises(ValueError):
        make_downloader(tmp_path, rec).download_pdf("notification", "1285240")
    assert not (tmp_path / "notification" / "1285240.pdf").exists()


def test_http_error_raises_and_saves_nothing(tmp_path: Path) -> None:
    rec = Recorder(status=404)
    with pytest.raises(httpx.HTTPStatusError):
        make_downloader(tmp_path, rec).download_pdf("notification", "1285240")
    assert list(tmp_path.rglob("*.pdf")) == []


@pytest.mark.parametrize("bad_id", ["../etc/passwd", "12/34", "", "a b", "1285240?x=1"])
def test_rejects_unsafe_ids(tmp_path: Path, bad_id: str) -> None:
    rec = Recorder()
    with pytest.raises(ValueError):
        make_downloader(tmp_path, rec).download_pdf("notification", bad_id)
    assert rec.urls == []


def test_unwraps_pdf_inside_java_serialized_bytes(tmp_path: Path) -> None:
    rec = Recorder(body=JAVA_HEADER + FAKE_PDF)
    path = make_downloader(tmp_path, rec).download_pdf("attachment", "4028328c9e27")
    assert path.read_bytes() == FAKE_PDF


def test_rejects_java_wrapper_without_pdf_inside(tmp_path: Path) -> None:
    rec = Recorder(body=JAVA_HEADER + b"just some other bytes")
    with pytest.raises(ValueError):
        make_downloader(tmp_path, rec).download_pdf("attachment", "4028328c9e27")
    assert list(tmp_path.rglob("*.pdf")) == []
