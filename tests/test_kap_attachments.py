from pathlib import Path

import httpx
import pytest

from arzname.sources.kap import Attachment, KapDownloader, parse_attachments

FIXTURES = Path(__file__).parent / "fixtures"
ID_1 = "4028328d8f3f7793018f63519d817521"
ID_2 = "4028328d8f3f7793018f63519d817522"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_parses_one_attachment() -> None:
    result = parse_attachments(load("kap_notification_one_attachment.html"))
    assert result == [Attachment(obj_id=ID_1, file_name="İzahname1.pdf", extension="pdf")]


def test_parses_two_attachments_in_order() -> None:
    result = parse_attachments(load("kap_notification_two_attachments.html"))
    assert [a.obj_id for a in result] == [ID_1, ID_2]
    assert result[1].file_name == "Ek Tablo.xlsx"
    assert result[1].extension == "xlsx"


def test_notification_without_attachments_gives_empty_list() -> None:
    assert parse_attachments(load("kap_notification_no_attachments.html")) == []


def test_unknown_page_structure_raises() -> None:
    with pytest.raises(ValueError):
        parse_attachments(load("kap_notification_unknown_structure.html"))


def test_count_mismatch_raises() -> None:
    # The page says 2 attachments but we can only find 1: the structure probably changed.
    html = load("kap_notification_one_attachment.html").replace(
        '\\"attachmentCount\\":1', '\\"attachmentCount\\":2'
    )
    with pytest.raises(ValueError):
        parse_attachments(html)


class HtmlServer:
    def __init__(self, html: str) -> None:
        self.html = html
        self.urls: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.urls.append(str(request.url))
        return httpx.Response(200, content=self.html.encode("utf-8"))


def make_downloader(tmp_path: Path, server: HtmlServer) -> KapDownloader:
    client = httpx.Client(transport=httpx.MockTransport(server.handler))
    return KapDownloader(
        cache_dir=tmp_path, client=client, sleep=lambda _s: None, clock=lambda: 100.0
    )


def test_list_attachments_requests_notification_page(tmp_path: Path) -> None:
    server = HtmlServer(load("kap_notification_one_attachment.html"))
    result = make_downloader(tmp_path, server).list_attachments("1285222")
    assert [a.obj_id for a in result] == [ID_1]
    assert server.urls == ["https://www.kap.org.tr/tr/Bildirim/1285222"]


def test_list_attachments_caches_the_page(tmp_path: Path) -> None:
    server = HtmlServer(load("kap_notification_one_attachment.html"))
    downloader = make_downloader(tmp_path, server)
    first = downloader.list_attachments("1285222")
    second = downloader.list_attachments("1285222")
    assert first == second
    assert len(server.urls) == 1
    assert (tmp_path / "notification_html" / "1285222.html").exists()


def test_list_attachments_rejects_unsafe_id(tmp_path: Path) -> None:
    server = HtmlServer("")
    with pytest.raises(ValueError):
        make_downloader(tmp_path, server).list_attachments("../x")
    assert server.urls == []
